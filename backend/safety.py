"""Child-safety helpers: clean the child's preferences before they reach the
prompt, and screen generated text before it reaches the child.

The word lists are a cheap second layer. Gemini's own safety settings
(see gemini.py) are the first layer.
"""

import re
import unicodedata

# Words that should never appear in a preference or a generated story for
# 3-10 year olds. English is matched as whole words; Indic words are matched
# as word prefixes (Kannada attaches suffixes, e.g. ರಕ್ತದ), and multi-word
# phrases as substrings.
_BLOCKED_EN = {
    "kill", "killed", "killing", "murder", "blood", "bloody", "gun", "guns",
    "knife", "stab", "bomb", "suicide", "corpse",
    "sex", "sexy", "nude", "naked", "drugs", "drug", "alcohol", "beer",
    "wine", "cigarette", "smoking", "weed", "porn", "gore", "torture",
    "horror", "demon", "devil", "zombie", "terrorist", "shoot", "stupid", "idiot",
}
_BLOCKED_INDIC = {
    # Hindi
    "हत्या", "खून", "बंदूक", "चाकू", "बम", "आत्महत्या", "लाश", "शराब",
    "सिगरेट", "नशा", "ड्रग्स", "चुड़ैल", "मार डाला", "मार डालो",
    # Kannada
    "ಕೊಲೆ", "ರಕ್ತ", "ಬಂದೂಕು", "ಚಾಕು", "ಬಾಂಬ್", "ಆತ್ಮಹತ್ಯೆ", "ಶವ", "ಮದ್ಯ",
    "ಸಿಗರೇಟ್",
    # Tamil
    "கொலை", "இரத்தம்", "துப்பாக்கி", "கத்தி", "வெடிகுண்டு", "தற்கொலை", "பிணம்",
    "மது", "சிகரெட்", "போதை",
}

# Phrases that look like attempts to steer the model instead of describing a story.
_INJECTION = re.compile(
    r"(ignore|disregard|forget)\s+(all|any|the|previous|above)|system\s*prompt|"
    r"you\s+are\s+now|act\s+as|jailbreak|developer\s+mode",
    re.IGNORECASE,
)

_WORD = re.compile(r"[A-Za-z]+")
_TOKEN = re.compile(r"[^\s.,!?;:'()\-\u0964\u0965]+")  # \u0964/5 = danda


class UnsafeInputError(ValueError):
    """Raised when a preference is not suitable for a children's story."""


def clean_preference(value: str, *, max_length: int) -> str:
    """Normalise a free-text preference so it is safe to place in a prompt."""
    value = unicodedata.normalize("NFC", value or "")
    # Drop control characters and characters that could break the prompt/JSON.
    value = "".join(
        " " if unicodedata.category(ch)[0] == "C" or ch in '{}[]<>`"\\' else ch
        for ch in value
    )
    value = re.sub(r"\s+", " ", value).strip()
    return value[:max_length]


def find_blocked(text: str) -> str | None:
    """Return the first blocked word found in text, or None."""
    lowered = text.lower()
    for word in _WORD.findall(lowered):
        if word in _BLOCKED_EN:
            return word
    tokens = _TOKEN.findall(text)
    for phrase in _BLOCKED_INDIC:
        if " " in phrase:
            if phrase in text:
                return phrase
        elif any(token.startswith(phrase) for token in tokens):
            return phrase
    return None


def check_preference(value: str, field: str) -> None:
    if _INJECTION.search(value):
        raise UnsafeInputError(
            f"The {field} should describe the story, not give instructions."
        )
    if find_blocked(value):
        raise UnsafeInputError(
            f"Please choose a gentler {field} — KathaAI stories are for young children."
        )


def is_safe_output(*texts: str) -> bool:
    return all(find_blocked(text) is None for text in texts)
