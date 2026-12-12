
"""YouTube transcript extraction using Supadata API."""

import os
import re
import time
from typing import Optional

import requests


def extract_video_id(url: str) -> Optional[str]:
    if not url:
        return None

    patterns = [
        r"(?:youtube\.com/watch\?.*?[&]v=|youtube\.com/watch\?v=)([A-Za-z0-9_-]{11})",
        r"youtu\.be/([A-Za-z0-9_-]{11})",
        r"youtube\.com/embed/([A-Za-z0-9_-]{11})",
        r"youtube\.com/shorts/([A-Za-z0-9_-]{11})",
        r"youtube\.com/live/([A-Za-z0-9_-]{11})",
    ]

    for pattern in patterns:
        match = re.search(pattern, url.strip())
        if match:
            return match.group(1)

    if re.fullmatch(r"[A-Za-z0-9_-]{11}", url.strip()):
        return url.strip()

    return None


def _get_supadata_key() -> str:
    key = os.getenv("SUPADATA_API_KEY", "").strip()

    if not key:
        try:
            import streamlit as st
            key = str(st.secrets.get("SUPADATA_API_KEY", "")).strip()
        except Exception:
            pass

    if not key:
        raise RuntimeError(
            "SUPADATA_API_KEY is missing. Add it to Streamlit Secrets."
        )

    return key


def get_transcript(url: str, language: str = "en") -> str:
    if not extract_video_id(url):
        raise ValueError("Invalid YouTube URL.")

    api_key = _get_supadata_key()

    headers = {
        "x-api-key": api_key,
        "Accept": "application/json",
    }

    params = {
        "url": url.strip(),
        "lang": language,
        "text": "true",
        "mode": "auto",
    }

    response = requests.get(
        "https://api.supadata.ai/v1/transcript",
        headers=headers,
        params=params,
        timeout=60,
    )

    if response.status_code not in (200, 202):
        try:
            error = response.json()
        except Exception:
            error = response.text

        raise RuntimeError(
            f"Supadata error ({response.status_code}): {error}"
        )

    data = response.json()

    # Handle asynchronous transcript jobs.
    if data.get("jobId"):
        job_id = data["jobId"]
        result_url = f"https://api.supadata.ai/v1/transcript/{job_id}"

        for _ in range(40):
            time.sleep(3)

            result = requests.get(
                result_url,
                headers=headers,
                timeout=30,
            )

            result.raise_for_status()
            job = result.json()
            status = job.get("status")

            if status == "completed":
                data = job.get("result", job)
                break

            if status == "failed":
                raise RuntimeError(
                    f"Supadata transcription failed: {job}"
                )
        else:
            raise TimeoutError(
                "Supadata transcription is taking too long. Try again later."
            )

    content = data.get("content", "")

    if isinstance(content, list):
        content = " ".join(
            str(item.get("text", "")) if isinstance(item, dict)
            else str(item)
            for item in content
        )

    transcript = str(content).strip()

    if not transcript:
        raise RuntimeError(
            f"Supadata returned no transcript. Response: {data}"
        )

    return transcript
