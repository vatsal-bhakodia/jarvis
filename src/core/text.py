"""Small, dependency-free helpers for understanding spoken text."""

import re

_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_TENS_RE = re.compile(
    rf"\b({'|'.join(_TENS)})(?:[\s-](one|two|three|four|five|six|seven|eight|nine))?\b", re.I
)
_UNITS_RE = re.compile(rf"\b({'|'.join(_UNITS)})\b", re.I)


def words_to_numbers(text: str) -> str:
    """'twenty five minutes' -> '25 minutes'."""
    text = _TENS_RE.sub(
        lambda m: str(_TENS[m[1].lower()] + (_UNITS[m[2].lower()] if m[2] else 0)), text
    )
    return _UNITS_RE.sub(lambda m: str(_UNITS[m[1].lower()]), text)


def has_word(text: str, *words: str) -> bool:
    """True if any of the words/phrases occurs on word boundaries."""
    return any(re.search(rf"\b{re.escape(w)}\b", text, re.I) for w in words)


def strip_words(text: str, *words: str) -> str:
    """Remove whole words/phrases (never parts of other words)."""
    for word in words:
        text = re.sub(rf"\b{re.escape(word)}\b", " ", text, flags=re.I)
    return " ".join(text.split())


def is_yes(text) -> bool:
    return bool(text) and has_word(text, "yes", "yeah", "yep", "sure", "correct", "ok", "okay") \
        and not has_word(text, "no", "not")
