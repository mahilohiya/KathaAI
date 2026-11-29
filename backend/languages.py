"""Per-language settings: prompt wording, script validation and TTS codes."""

import re
from dataclasses import dataclass
from typing import Literal

LanguageCode = Literal["hi", "kn", "ta"]


@dataclass(frozen=True)
class Language:
    code: str
    name: str  # English name, used inside prompts
    script: str  # Script name, used inside prompts
    tts_code: str  # BCP-47 code for Sarvam / browser speech
    script_pattern: re.Pattern


LANGUAGES: dict[str, Language] = {
    "hi": Language(
        code="hi",
        name="Hindi",
        script="Devanagari",
        tts_code="hi-IN",
        script_pattern=re.compile(r"[ऀ-ॿ]"),
    ),
    "kn": Language(
        code="kn",
        name="Kannada",
        script="Kannada",
        tts_code="kn-IN",
        script_pattern=re.compile(r"[ಀ-೿]"),
    ),
    "ta": Language(
        code="ta",
        name="Tamil",
        script="Tamil",
        tts_code="ta-IN",
        script_pattern=re.compile(r"[஀-௿]"),
    ),
}

_LATIN = re.compile(r"[A-Za-z]")


def get_language(code: str) -> Language:
    try:
        return LANGUAGES[code]
    except KeyError as exc:  # pragma: no cover - guarded by pydantic Literal
        raise ValueError(f"Unsupported language: {code}") from exc


def is_in_script(text: str, code: str) -> bool:
    """True when text uses the language's script, with no Latin letters and
    no letters from another supported Indic script."""
    lang = get_language(code)
    if not lang.script_pattern.search(text) or _LATIN.search(text):
        return False
    for other in LANGUAGES.values():
        if other.code != code and other.script_pattern.search(text):
            return False
    return True
