import asyncio
import json
import os
import re
from urllib.parse import quote

import httpx


GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
GEMINI_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"{quote(GEMINI_MODEL, safe='')}:generateContent"
)

# Transient HTTP status codes that warrant a retry
_RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
# Maximum attempts for transient failures (1 initial + 2 retries)
_MAX_ATTEMPTS = 3


class GeminiError(RuntimeError):
    """A safe, user-independent description of a Gemini request failure."""


def _extract_json(text: str) -> dict:
    """Extract the first JSON object from the model's text response."""
    text = text.strip()
    # Strip markdown code fences if present
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text.strip())
        return json.loads(text.strip())
    # Try a direct parse first (model returned bare JSON)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Fall back: find the first {...} block in case of leading prose
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        return json.loads(match.group())
    raise json.JSONDecodeError("No JSON object found", text, 0)


def _is_hindi_text(text: str) -> bool:
    return bool(re.search(r"[\u0900-\u097F]", text)) and not re.search(
        r"[A-Za-z]", text
    )


async def generate_story_json(prompt: str) -> dict:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise GeminiError("GEMINI_API_KEY is not configured")

    last_status: int = 0
    last_exc: Exception | None = None

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(120.0, connect=15.0)
    ) as client:
        for attempt in range(_MAX_ATTEMPTS):
            if attempt > 0:
                # Short fixed backoff: 1s, then 2s
                wait = attempt
                await asyncio.sleep(wait)
            try:
                response = await client.post(
                    f"{GEMINI_API_URL}?key={api_key}",
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "temperature": 0.8,
                            "maxOutputTokens": 800,
                        },
                    },
                )
            except httpx.TimeoutException as exc:
                last_exc = exc
                continue  # treat timeout as transient, retry
            except httpx.HTTPError as exc:
                last_exc = exc
                continue  # treat network errors as transient, retry

            last_status = response.status_code
            last_exc = None
            if response.status_code not in _RETRYABLE_STATUSES:
                break
            # Retryable status — keep looping

    # Surface the final outcome after all attempts
    if last_exc is not None:
        if isinstance(last_exc, httpx.TimeoutException):
            raise GeminiError("Gemini API request timed out after multiple attempts") from last_exc
        raise GeminiError("Gemini API network request failed") from last_exc

    if last_status == 429:
        raise GeminiError(
            "Gemini rate limit or free-tier quota reached (HTTP 429). Check AI Studio usage and retry later."
        )
    if last_status in (401, 403):
        raise GeminiError(
            f"Gemini rejected the API key or project access (HTTP {last_status})."
        )
    if last_status == 404:
        raise GeminiError(
            "Gemini model was not found (HTTP 404). Check GEMINI_MODEL in .env."
        )
    if last_status in (500, 502, 503, 504):
        raise GeminiError(
            f"Gemini is temporarily unavailable (HTTP {last_status}) after {_MAX_ATTEMPTS} attempts. Please try again shortly."
        )
    if last_status >= 400:
        raise GeminiError(f"Gemini API returned HTTP {last_status}")

    try:
        content = response.json()["candidates"][0]["content"]["parts"][0]["text"]
        data = _extract_json(content)
    except (KeyError, IndexError, json.JSONDecodeError, TypeError) as exc:
        raise GeminiError("Gemini returned an invalid story response") from exc

    if not isinstance(data, dict):
        raise GeminiError("Gemini returned an invalid story object")

    title = data.get("title")
    text = data.get("text")
    choices = data.get("choices", [])
    if not isinstance(title, str) or not title.strip():
        raise GeminiError("Gemini returned an incomplete story title")
    if not isinstance(text, str) or not text.strip():
        raise GeminiError("Gemini returned an incomplete story response")
    if not isinstance(choices, list):
        raise GeminiError("Gemini returned an invalid choices list")
    title = title.strip()
    text = text.strip()
    if not _is_hindi_text(title) or not _is_hindi_text(text):
        raise GeminiError("Gemini returned story content that is not Hindi-only")

    normalized_choices = []
    for index, choice in enumerate(choices[:2], start=1):
        if not isinstance(choice, dict):
            raise GeminiError("Gemini returned an invalid choice")
        choice_text = choice.get("text")
        if not isinstance(choice_text, str):
            raise GeminiError("Gemini returned an invalid choice")
        choice_text = choice_text.strip()
        if choice_text:
            if not _is_hindi_text(choice_text):
                raise GeminiError("Gemini returned a choice that is not Hindi-only")
            normalized_choices.append(
                {"id": choice.get("id") or f"choice-{index}", "text": choice_text}
            )

    return {"title": title, "text": text, "choices": normalized_choices}
