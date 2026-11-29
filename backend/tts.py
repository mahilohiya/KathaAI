"""Narration with Sarvam AI or Google text-to-speech fallback.

Uses Sarvam Bulbul when SARVAM_API_KEY is configured, and falls back to
Google TTS so Kannada, Tamil, and Hindi narration always work.
"""

import base64
import hashlib
import os
import re
from collections import OrderedDict

import httpx

from backend.languages import get_language

SARVAM_URL = "https://api.sarvam.ai/text-to-speech"
GOOGLE_TTS_URL = "https://translate.google.com/translate_tts"
_MAX_CHARS = 2000  # Sarvam allows 2500; stay under it and split on sentences
_CACHE_SIZE = 64
_cache: OrderedDict[str, tuple[list[str], str]] = OrderedDict()


class TTSError(RuntimeError):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def tts_configured() -> bool:
    return True


def split_text(text: str, limit: int = _MAX_CHARS) -> list[str]:
    """Split on sentence ends (। . ! ?) so each chunk is under the limit."""
    sentences = re.split(r"(?<=[।.!?])\s+", text.strip())
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        while len(sentence) > limit:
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


def split_text_short(text: str, limit: int = 150) -> list[str]:
    """Split on sentence/clause ends for Google TTS query limits."""
    sentences = re.split(r"(?<=[।.!?\n])\s+", text.strip())
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        while len(sentence) > limit:
            sub = re.split(r"([,،၊]+|\s+)", sentence)
            piece = ""
            for p in sub:
                if len(piece) + len(p) <= limit:
                    piece += p
                else:
                    if piece.strip():
                        chunks.append(piece.strip())
                    piece = p
            if piece.strip():
                sentence = piece.strip()
            else:
                sentence = ""
        if not sentence:
            continue
        if len(current) + len(sentence) + 1 <= limit:
            current = f"{current} {sentence}".strip()
        else:
            if current:
                chunks.append(current)
            current = sentence
    if current:
        chunks.append(current)
    return chunks


async def synthesize_sarvam(text: str, language: str, api_key: str) -> list[str]:
    lang = get_language(language)
    body_base = {
        "language_code": lang.tts_code,
        "model": os.getenv("SARVAM_MODEL", "bulbul:v3"),
        "pace": 0.9,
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
    return audios


async def synthesize_google(text: str, language: str) -> list[str]:
    lang = get_language(language)
    chunks = split_text_short(text)
    audios: list[str] = []
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
    }
    async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
        for chunk in chunks:
            try:
                response = await client.get(
                    GOOGLE_TTS_URL,
                    params={"ie": "UTF-8", "q": chunk, "tl": lang.code, "client": "tw-ob"},
                    headers=headers,
                )
            except httpx.HTTPError as exc:
                raise TTSError("Could not reach narration service.", 503) from exc
            if response.status_code >= 400:
                raise TTSError(f"Narration service failed (HTTP {response.status_code}).", 503)
            audios.append(base64.b64encode(response.content).decode("ascii"))
    return audios


async def synthesize(text: str, language: str) -> tuple[list[str], str]:
    lang = get_language(language)
    cache_key = hashlib.sha256(f"{lang.code}:{text}".encode()).hexdigest()
    if cache_key in _cache:
        _cache.move_to_end(cache_key)
        return _cache[cache_key]

    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if api_key:
        try:
            audios = await synthesize_sarvam(text, language, api_key)
            result = (audios, "audio/wav")
        except TTSError:
            audios = await synthesize_google(text, language)
            result = (audios, "audio/mpeg")
    else:
        audios = await synthesize_google(text, language)
        result = (audios, "audio/mpeg")

    _cache[cache_key] = result
    while len(_cache) > _CACHE_SIZE:
        _cache.popitem(last=False)
    return result
