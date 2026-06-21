"""Word-boundary blacklist matching with basic leetspeak normalization.

Leet substitutions are one-to-one character swaps, so the normalized
string stays the same length/shape as the original — word boundaries
line up exactly, no offset bookkeeping needed.
"""

import re

_LEET_MAP = str.maketrans({"4": "a", "@": "a", "3": "e", "1": "i", "!": "i", "0": "o", "$": "s", "5": "s", "7": "t"})


def normalize(text: str) -> str:
    return text.lower().translate(_LEET_MAP)


def build_pattern(words: list[str]) -> re.Pattern | None:
    if not words:
        return None
    escaped = "|".join(re.escape(w.lower()) for w in words)
    return re.compile(rf"\b(?:{escaped})\b", re.IGNORECASE)


def find_match(text: str, words: list[str]) -> str | None:
    pattern = build_pattern(words)
    if pattern is None:
        return None
    match = pattern.search(normalize(text))
    return match.group(0) if match else None
