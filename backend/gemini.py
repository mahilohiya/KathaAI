import asyncio
import json
import os
import re
from urllib.parse import quote

import httpx

from backend.languages import get_language, is_in_script
from backend.safety import is_safe_output


def _model() -> str:
    return os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")


def _api_url() -> str:
    return (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{quote(_model(), safe='')}:generateContent"
    )


# Transient HTTP status codes that warrant a retry
_RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
# Maximum attempts for transient failures (1 initial + 2 retries)
_MAX_ATTEMPTS = 3
# Attempts when Gemini answers but the content fails validation
# (wrong script, unsafe word, broken JSON)
_MAX_CONTENT_ATTEMPTS = 2

# Gemini's own filters are the first safety layer; block at the lowest threshold.
SAFETY_SETTINGS = [
    {"category": category, "threshold": "BLOCK_LOW_AND_ABOVE"}
    for category in (
        "HARM_CATEGORY_HARASSMENT",
        "HARM_CATEGORY_HATE_SPEECH",
        "HARM_CATEGORY_SEXUALLY_EXPLICIT",
        "HARM_CATEGORY_DANGEROUS_CONTENT",
    )
]

STORY_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING"},
        "text": {"type": "STRING"},
        "choices": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {"id": {"type": "STRING"}, "text": {"type": "STRING"}},
                "required": ["id", "text"],
            },
        },
    },
    "required": ["title", "text", "choices"],
}

QUIZ_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "questions": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "question": {"type": "STRING"},
                    "options": {"type": "ARRAY", "items": {"type": "STRING"}},
                    "answer_index": {"type": "INTEGER"},
                },
                "required": ["question", "options", "answer_index"],
            },
        }
    },
    "required": ["questions"],
}


class GeminiError(RuntimeError):
    """A safe, user-independent description of a Gemini request failure.

    status is the HTTP status the API should answer with:
    503 = temporary (quota, timeout, outage), 502 = bad model output,
    422 = blocked by safety filters, 500 = server misconfiguration.
    """

    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


class ContentError(GeminiError):
    """Gemini answered, but the content failed validation. Worth one retry."""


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
    return is_in_script(text, "hi")


async def _call_gemini(prompt: str, schema: dict, max_tokens: int) -> dict:
    """POST to Gemini with retries for transient failures; return parsed JSON."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise GeminiError("GEMINI_API_KEY is not configured on the server.", 500)

    last_status: int = 0
    last_exc: Exception | None = None
    response: httpx.Response | None = None

    async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=15.0)) as client:
        for attempt in range(_MAX_ATTEMPTS):
            if attempt > 0:
                await asyncio.sleep(attempt)  # 1s, then 2s
            try:
                response = await client.post(
                    _api_url(),
                    headers={"x-goog-api-key": api_key},
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "safetySettings": SAFETY_SETTINGS,
                        "generationConfig": {
                            "temperature": 0.8,
                            "maxOutputTokens": max_tokens,
                            "responseMimeType": "application/json",
                            "responseSchema": schema,
                        },
                    },
                )
            except httpx.TimeoutException as exc:
                last_exc = exc
                continue
            except httpx.HTTPError as exc:
                last_exc = exc
                continue

            last_status = response.status_code
            last_exc = None
            if response.status_code not in _RETRYABLE_STATUSES:
                break

    if last_exc is not None:
        if isinstance(last_exc, httpx.TimeoutException):
            raise GeminiError("Gemini API request timed out after multiple attempts.", 503) from last_exc
        raise GeminiError("Gemini API network request failed.", 503) from last_exc

    if last_status == 429:
        raise GeminiError(
            "Gemini rate limit or free-tier quota reached (HTTP 429). Check AI Studio usage and retry later.",
            503,
        )
    if last_status in (401, 403):
        raise GeminiError(f"Gemini rejected the API key or project access (HTTP {last_status}).", 500)
    if last_status == 404:
        raise GeminiError("Gemini model was not found (HTTP 404). Check GEMINI_MODEL in .env.", 500)
    if last_status in (500, 502, 503, 504):
        raise GeminiError(
            f"Gemini is temporarily unavailable (HTTP {last_status}) after {_MAX_ATTEMPTS} attempts. Please try again shortly.",
            503,
        )
    if last_status >= 400:
        raise GeminiError(f"Gemini API returned HTTP {last_status}.")

    assert response is not None
    try:
        body = response.json()
    except ValueError as exc:
        raise ContentError("Gemini returned an unreadable response.") from exc

    if body.get("promptFeedback", {}).get("blockReason"):
        raise GeminiError("That story idea was blocked by the safety filter. Try a different theme.", 422)
    candidates = body.get("candidates") or []
    if candidates and candidates[0].get("finishReason") in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST"):
        raise ContentError("Gemini's safety filter stopped this scene.")
    try:
        content = candidates[0]["content"]["parts"][0]["text"]
        data = _extract_json(content)
    except (KeyError, IndexError, json.JSONDecodeError, TypeError) as exc:
        raise ContentError("Gemini returned an invalid story response.") from exc
    if not isinstance(data, dict):
        raise ContentError("Gemini returned an invalid story object.")
    return data


def _validate_story(data: dict, language: str) -> dict:
    name = get_language(language).name
    title = data.get("title")
    text = data.get("text")
    choices = data.get("choices", [])
    if not isinstance(title, str) or not title.strip():
        raise ContentError("Gemini returned an incomplete story title.")
    if not isinstance(text, str) or not text.strip():
        raise ContentError("Gemini returned an incomplete story response.")
    if not isinstance(choices, list):
        raise ContentError("Gemini returned an invalid choices list.")
    title, text = title.strip(), text.strip()
    if not is_in_script(title, language) or not is_in_script(text, language):
        raise ContentError(f"Gemini returned story content that is not {name}-only.")

    normalized_choices = []
    for index, choice in enumerate(choices[:2], start=1):
        if not isinstance(choice, dict) or not isinstance(choice.get("text"), str):
            raise ContentError("Gemini returned an invalid choice.")
        choice_text = choice["text"].strip()
        if not choice_text:
            continue
        if not is_in_script(choice_text, language):
            raise ContentError(f"Gemini returned a choice that is not {name}-only.")
        # Always use our own IDs so they are unique and predictable.
        normalized_choices.append({"id": f"choice-{index}", "text": choice_text})

    if len(normalized_choices) == 2 and normalized_choices[0]["text"] == normalized_choices[1]["text"]:
        raise ContentError("Gemini returned two identical choices.")

    if not is_safe_output(title, text, *(c["text"] for c in normalized_choices)):
        raise ContentError("Generated scene failed the child-safety check.")

    return {"title": title, "text": text, "choices": normalized_choices}


def _validate_quiz(data: dict, language: str) -> dict:
    questions = data.get("questions")
    if not isinstance(questions, list) or not questions:
        raise ContentError("Gemini returned no quiz questions.")
    cleaned = []
    for item in questions[:5]:
        if not isinstance(item, dict):
            raise ContentError("Gemini returned an invalid quiz question.")
        question = item.get("question")
        options = item.get("options")
        answer = item.get("answer_index")
        if not isinstance(question, str) or not isinstance(options, list) or not isinstance(answer, int):
            raise ContentError("Gemini returned an invalid quiz question.")
        options = [o.strip() for o in options if isinstance(o, str) and o.strip()]
        if len(options) < 2 or not 0 <= answer < len(options):
            raise ContentError("Gemini returned a quiz question without a valid answer.")
        if not all(is_in_script(t, language) for t in [question, *options]):
            raise ContentError("Gemini returned quiz text in the wrong language.")
        if not is_safe_output(question, *options):
            raise ContentError("Quiz failed the child-safety check.")
        cleaned.append({"question": question.strip(), "options": options, "answer_index": answer})
    return {"questions": cleaned}


async def _generate_validated(prompt: str, schema: dict, max_tokens: int, validate) -> dict:
    last: ContentError | None = None
    for _ in range(_MAX_CONTENT_ATTEMPTS):
        try:
            return validate(await _call_gemini(prompt, schema, max_tokens))
        except ContentError as exc:
            last = exc
    assert last is not None
    raise last


async def generate_story_json(prompt: str, language: str = "hi") -> dict:
    return await _generate_validated(
        prompt, STORY_SCHEMA, 2048, lambda data: _validate_story(data, language)
    )


async def generate_quiz_json(prompt: str, language: str = "hi") -> dict:
    return await _generate_validated(
        prompt, QUIZ_SCHEMA, 2048, lambda data: _validate_quiz(data, language)
    )
