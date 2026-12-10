"""Ollama connection and multilingual study-note generation."""
from __future__ import annotations

import os
import re
import socket
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

DEFAULT_MODEL = "llama3.2:1b"
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")

LANGUAGE_INSTRUCTIONS = {
    "English": "Write entirely in natural, clear English.",
    "Hindi": "Write entirely in natural Hindi using Devanagari script (हिन्दी). Do not answer in English except standard technical terms, acronyms, code, and proper nouns.",
    "Marathi": "Write entirely in natural Marathi using Devanagari script (मराठी). Do not answer in Hindi or English except standard technical terms, acronyms, code, and proper nouns.",
    "Hinglish": "Write in natural Hinglish: explain in conversational Hindi written in Latin letters, while retaining standard technical terms in English.",
    "Spanish": "Write entirely in natural Spanish.",
    "French": "Write entirely in natural French.",
    "German": "Write entirely in natural German.",
    "Portuguese": "Write entirely in natural Portuguese.",
    "Italian": "Write entirely in natural Italian.",
    "Russian": "Write entirely in natural Russian using Cyrillic script.",
    "Arabic": "Write entirely in natural Arabic using Arabic script. Use right-to-left text.",
    "Bengali": "Write entirely in natural Bengali using Bengali script.",
    "Tamil": "Write entirely in natural Tamil using Tamil script.",
    "Telugu": "Write entirely in natural Telugu using Telugu script.",
    "Gujarati": "Write entirely in natural Gujarati using Gujarati script.",
    "Japanese": "Write entirely in natural Japanese using appropriate Japanese scripts.",
    "Korean": "Write entirely in natural Korean using Hangul.",
    "Chinese (Simplified)": "Write entirely in Simplified Chinese.",
}


def check_ollama(model: str = DEFAULT_MODEL, base_url: str | None = None) -> tuple[bool, str]:
    """Check Ollama availability and whether the selected model is installed."""
    endpoint = (base_url or OLLAMA_BASE_URL).rstrip("/")
    try:
        response = requests.get(f"{endpoint}/api/tags", timeout=6)
        response.raise_for_status()
        models = [item.get("name", "") for item in response.json().get("models", [])]
        if not models:
            return True, "Ollama is running, but no models are installed."
        model_base = (model or DEFAULT_MODEL).split(":")[0]
        available = any(name == model or name.startswith(model_base + ":") for name in models)
        if available:
            return True, f"Connected · {model} is installed."
        return False, f"Ollama is running, but '{model}' is not installed. Run: ollama pull {model}"
    except requests.RequestException as exc:
        return False, f"Cannot reach Ollama at {endpoint}. Check that Ollama is running. ({exc})"


def _build_prompt(transcript: str, language: str, length: str, subject: str, extra_instructions: str) -> str:
    language_rule = LANGUAGE_INSTRUCTIONS.get(language, f"Write entirely in {language}.")
    length_rules = {
        "Quick Revision": "Create concise revision notes with only the essential concepts.",
        "Short": "Create short but complete notes with clear explanations.",
        "Detailed": "Create detailed notes with definitions, explanations, examples, and connections between concepts.",
        "Exam Ready": "Create exam-oriented notes with definitions, key points, examples, comparisons, and likely questions with answers.",
    }
    return f"""You are NoteCraft AI, a precise university study-notes writer.

NON-NEGOTIABLE OUTPUT LANGUAGE:
{language_rule}
The entire explanation, headings, summaries, questions, and answers must follow the selected language. Do not silently switch to English. Keep only standard technical terms, programming syntax, abbreviations, and proper nouns in their conventional form. If the source transcript is in a different language, translate and explain it in the selected output language without changing the meaning.

SUBJECT: {subject.strip() or 'Identify the subject from the lecture.'}
NOTE STYLE: {length_rules.get(length, length_rules['Detailed'])}

QUALITY RULES:
- Use only facts supported by the transcript. Do not invent details or claim the lecturer said something that is absent.
- Explain concepts clearly for a beginner engineering student.
- Correct obvious transcription errors without changing technical meaning.
- Expand an abbreviation on first use when the transcript provides enough context.
- Avoid repetitive filler, generic AI introductions, and fake quotations.
- Use natural, student-friendly wording, not robotic phrases.
- If a topic is unclear in the transcript, mark it as unclear rather than guessing.

NOTEBOOK STRUCTURE:
# [Accurate topic title]
## Learning objectives
## Key definitions
## Concepts explained
Use numbered subsections where helpful. Explain what, why, and how.
## Examples from the lecture
## Important points for exams
## Quick revision summary
## Practice questions with answers

FORMATTING RULES:
- Use clean Markdown tables whenever comparing two or more concepts, listing properties, showing syntax differences, or organizing structured data.
- Every Markdown table must include a header row and a separator row, for example: | Concept | Meaning |\n|---|---|.
- Keep table cells concise. Do not put multi-paragraph explanations inside table cells; explain those below the table.
- Use consistent column counts in every row. Do not create pseudo-tables using spaces.
- Prefer headings, bullets and numbered steps for content that is not naturally tabular.

ADDITIONAL INSTRUCTIONS:
{extra_instructions.strip() or 'Prioritize clarity, accuracy, and exam usefulness.'}

LECTURE TRANSCRIPT:
---
{transcript[:28000]}
---

Return only the completed study notes. Do not add a preamble about being an AI.""".strip()


def _mostly_devanagari(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return False
    devanagari = sum("\u0900" <= c <= "\u097f" for c in letters)
    return devanagari / len(letters) >= 0.28


def _http_session() -> requests.Session:
    """Create a retrying HTTP session for transient network failures."""
    session = requests.Session()
    retry = Retry(total=2, connect=2, read=1, backoff_factor=0.6,
                  status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=frozenset({"GET", "POST"}))
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def check_groq(api_key: str) -> tuple[bool, str]:
    """Check Groq reachability and distinguish DNS, network and key errors."""
    if not api_key:
        return False, "Groq API key is missing. Add GROQ_API_KEY to Streamlit secrets."
    try:
        socket.getaddrinfo("api.groq.com", 443, type=socket.SOCK_STREAM)
        response = _http_session().get(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {api_key}"}, timeout=(8, 18),
        )
        if response.status_code == 401:
            return False, "Groq rejected the API key (HTTP 401). Check the key in Streamlit secrets."
        if response.status_code == 429:
            return False, "Groq is reachable, but the API rate limit was reached. Wait and try again."
        response.raise_for_status()
        return True, "Groq connected successfully. API key accepted."
    except socket.gaierror as exc:
        return False, ("DNS lookup failed for api.groq.com. This is a device/network DNS issue, "
                       "not an API-key error. Try another network, then run ipconfig /flushdns "
                       f"and nslookup api.groq.com. Details: {exc}")
    except requests.exceptions.SSLError as exc:
        return False, f"TLS/SSL connection to Groq failed. Check system date, proxy or antivirus HTTPS scanning. Details: {exc}"
    except requests.Timeout as exc:
        return False, f"Groq connection timed out. Check internet stability or try another network. Details: {exc}"
    except requests.ConnectionError as exc:
        return False, f"Could not connect to Groq. Check internet, DNS, firewall or proxy settings. Details: {exc}"
    except requests.HTTPError:
        return False, f"Groq returned HTTP {response.status_code}: {response.text[:250]}"
    except requests.RequestException as exc:
        return False, f"Groq network request failed: {exc}"


def generate_notes(
    transcript: str,
    model: str = DEFAULT_MODEL,
    language: str = "English",
    length: str = "Short",
    subject: str = "",
    extra_instructions: str = "",
    base_url: str | None = None,
    provider: str = "Ollama",
    api_key: str = "",
    groq_model: str = "llama-3.3-70b-versatile",
) -> str:
    """Generate notes using local Ollama or Groq cloud; retry Hindi/Marathi once."""
    if not transcript or not transcript.strip():
        raise ValueError("Transcript cannot be empty.")

    endpoint = (base_url or OLLAMA_BASE_URL).rstrip("/")
    selected_model = model or DEFAULT_MODEL
    selected_provider = (provider or "Ollama").strip().lower()
    prompt = _build_prompt(transcript, language, length, subject, extra_instructions)

    def ask(user_prompt: str) -> str:
        messages = [
            {"role": "system", "content": "Follow the requested output language exactly. Produce accurate educational notes grounded in the supplied transcript. Never fabricate."},
            {"role": "user", "content": user_prompt},
        ]
        try:
            if selected_provider == "groq":
                if not api_key:
                    raise RuntimeError("Groq API key is missing. Add GROQ_API_KEY to Streamlit secrets.")
                payload = {"model": groq_model, "messages": messages, "temperature": 0.2, "max_completion_tokens": 6000}
                response = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    json=payload,
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    timeout=180,
                )
                response.raise_for_status()
                answer = response.json()["choices"][0]["message"]["content"].strip()
            else:
                payload = {"model": selected_model, "messages": messages, "stream": False, "options": {"temperature": 0.2, "num_ctx": 8192}}
                response = requests.post(f"{endpoint}/api/chat", json=payload, timeout=420)
                response.raise_for_status()
                answer = response.json().get("message", {}).get("content", "").strip()
        except requests.Timeout as exc:
            raise RuntimeError(f"{selected_provider.title()} timed out. Try a shorter transcript or try again later.") from exc
        except requests.ConnectionError as exc:
            message = (
                "Cannot resolve api.groq.com. This is a DNS/network issue, not an API-key issue. "
                "Try a mobile hotspot, flush the Windows DNS cache, and check VPN/proxy/firewall settings."
                if selected_provider == "groq"
                else f"Cannot connect to {selected_provider.title()}. Check that the service is running and reachable."
            )
            raise RuntimeError(message) from exc
        except requests.HTTPError as exc:
            detail = response.text[:700] if "response" in locals() else str(exc)
            if response.status_code == 401 and selected_provider == "groq":
                raise RuntimeError("Groq rejected the API key. Check GROQ_API_KEY in Streamlit secrets.") from exc
            if response.status_code == 429:
                raise RuntimeError("The AI provider rate limit was reached. Wait and try again.") from exc
            raise RuntimeError(f"{selected_provider.title()} returned HTTP {response.status_code}: {detail}") from exc
        except (ValueError, KeyError, IndexError) as exc:
            raise RuntimeError(f"{selected_provider.title()} returned an invalid response.") from exc
        if not answer:
            raise RuntimeError("The AI returned an empty response. Try again.")
        return answer

    if selected_provider == "groq":
        selected_model = groq_model
    answer = ask(prompt)
    if language in {"Hindi", "Marathi"} and not _mostly_devanagari(answer):
        retry_prompt = (
            prompt
            + "\n\nIMPORTANT CORRECTION: Your previous response was not written in the requested language. "
              "Rewrite the complete notes in the selected language using Devanagari script. "
              "Do not use English sentences. Keep only technical terms and acronyms in English."
        )
        answer = ask(retry_prompt)
        if not _mostly_devanagari(answer):
            raise RuntimeError(
                f"The selected model ({selected_model}) did not reliably produce {language} text. "
                "Install a stronger multilingual Ollama model, such as qwen2.5:3b, then select it in the sidebar."
            )
    return answer
