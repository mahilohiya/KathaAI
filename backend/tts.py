"""Narration with Sarvam AI's Bulbul text-to-speech.

Docs: https://docs.sarvam.ai/api-reference/text-to-speech/convert
POST https://api.sarvam.ai/text-to-speech, header api-subscription-key,
body {text (<=2500 chars), language_code, model, speaker, pace},
response {request_id, audios: [base64 WAV]}.
"""

import hashlib
import os
import re
from collections import OrderedDict

import httpx

from backend.languages import get_language

SARVAM_URL = "https://api.sarvam.ai/text-to-speech"
_MAX_CHARS = 2000  # Sarvam allows 2500; stay under it and split on sentences
_CACHE_SIZE = 64
_cache: OrderedDict[str, list[str]] = OrderedDict()


class TTSError(RuntimeError):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def tts_configured() -> bool:
    return bool(os.getenv("SARVAM_API_KEY", "").strip())


def split_text(text: str, limit: int = _MAX_CHARS) -> list[str]:
    """Split on sentence ends (। . ! ?) so each chunk is under the limit."""
    sentences = re.split(r"(?<=[।.!?])\s+", text.strip())
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        while len(sentence) > limit:  # one very long sentence
            chunks.append(sentence[:limit])
            sentence = sentence[limit:]
        if len(current) + len(sentence) + 1 > limit and current:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        chunks.append(current)
    return chunks


async def synthesize(text: str, language: str) -> list[str]:
    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if not api_key:
        raise TTSError("Sarvam narration is not configured.", 503)

    lang = get_language(language)
    cache_key = hashlib.sha256(f"{lang.code}:{text}".encode()).hexdigest()
    if cache_key in _cache:
        _cache.move_to_end(cache_key)
        return _cache[cache_key]

    body_base = {
        "language_code": lang.tts_code,
        "model": os.getenv("SARVAM_MODEL", "bulbul:v3"),
        "pace": 0.9,  # a little slower for young listeners
    }
    speaker = os.getenv("SARVAM_SPEAKER", "").strip()
    if speaker:
        body_base["speaker"] = speaker

    audios: list[str] = []
    async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
        for chunk in split_text(text):
            try:
                response = await client.post(
                    SARVAM_URL,
                    headers={"api-subscription-key": api_key},
                    json={**body_base, "text": chunk},
                )
            except httpx.HTTPError as exc:
                raise TTSError("Could not reach Sarvam narration service.", 503) from exc
            if response.status_code == 429:
                raise TTSError("Sarvam narration quota reached. Try again later.", 503)
            if response.status_code in (401, 403):
                raise TTSError("Sarvam rejected the API key.", 500)
            if response.status_code >= 400:
                raise TTSError(f"Sarvam narration failed (HTTP {response.status_code}).")
            try:
                audios.extend(response.json()["audios"])
            except (ValueError, KeyError, TypeError) as exc:
                raise TTSError("Sarvam returned an invalid audio response.") from exc

    _cache[cache_key] = audios
    while len(_cache) > _CACHE_SIZE:
        _cache.popitem(last=False)
    return audios
