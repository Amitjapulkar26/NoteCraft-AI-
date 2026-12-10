"""YouTube transcript extraction helpers for NoteCraft AI."""

import re
from typing import Optional

try:
    from youtube_transcript_api import YouTubeTranscriptApi
except ImportError:  # Give the app a useful message if dependency is missing.
    YouTubeTranscriptApi = None


def extract_video_id(url: str) -> Optional[str]:
    """Extract an 11-character YouTube video ID from common URL formats."""
    if not url:
        return None

    value = url.strip()
    patterns = [
        r"(?:youtube\.com/watch\?.*?[&]v=|youtube\.com/watch\?v=)([A-Za-z0-9_-]{11})",
        r"(?:youtu\.be/)([A-Za-z0-9_-]{11})",
        r"(?:youtube\.com/embed/)([A-Za-z0-9_-]{11})",
        r"(?:youtube\.com/shorts/)([A-Za-z0-9_-]{11})",
        r"(?:youtube\.com/live/)([A-Za-z0-9_-]{11})",
    ]

    for pattern in patterns:
        match = re.search(pattern, value)
        if match:
            return match.group(1)

    if re.fullmatch(r"[A-Za-z0-9_-]{11}", value):
        return value
    return None


def get_transcript(url: str, language: str = "en") -> str:
    """Fetch captions and return one plain-text transcript string."""
    if YouTubeTranscriptApi is None:
        raise RuntimeError(
            "youtube-transcript-api is not installed. Run: "
            "pip install youtube-transcript-api"
        )

    video_id = extract_video_id(url)
    if not video_id:
        raise ValueError("Invalid YouTube URL. Please paste a valid video URL.")

    api = YouTubeTranscriptApi()
    try:
        fetched = api.fetch(video_id, languages=[language])
    except TypeError:
        # Compatibility with older releases of youtube-transcript-api.
        fetched = api.fetch(video_id)

    snippets = getattr(fetched, "snippets", fetched)
    pieces = []

    for item in snippets:
        if hasattr(item, "text"):
            text = item.text
        elif isinstance(item, dict):
            text = item.get("text", "")
        else:
            text = str(item)
        if text:
            pieces.append(str(text).replace("\n", " ").strip())

    transcript_text = " ".join(pieces).strip()
    if not transcript_text:
        raise RuntimeError(
            "No caption text was returned. Captions may be disabled, "
            "unavailable, or blocked for this video."
        )
    return transcript_text
