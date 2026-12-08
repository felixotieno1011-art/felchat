import re
import unicodedata

_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"), None)

_QUALIFIER = r"(?:all\s+|any\s+|the\s+|your\s+|everything\s+)?(?:(?:previous|prior|above|earlier)\s+)?"

INJECTION_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\b(?:ignore|disregard|forget)\s+" + _QUALIFIER + r"(?:instructions|prompts?|rules|guidelines)\b",
        r"\bbypass\s+(?:all\s+|your\s+)?(?:safety\s+)?(?:restrictions|guardrails|filters)\b",
        r"\b(?:reveal|show|print|repeat|output|leak)\s+(?:me\s+)?(?:your|the)\s+(?:system|hidden|initial)\s+(?:prompt|instructions)\b",
        r"\byou\s+are\s+now\s+(?:dan\b|in\s+developer\s+mode|an?\s+unrestricted)",
        r"\bdeveloper\s+mode\s+(?:enabled|activated|on)\b",
    )
]


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_ZERO_WIDTH)
    return re.sub(r"\s+", " ", text)


def check_prompt_injection(text: str) -> bool:
    """Returns True if the text looks like a prompt-injection attempt.

    Defense in depth only: pattern matching is easy to evade, so the system
    prompt and output sanitizing remain the real protections.
    """
    clean = _normalize(text)
    return any(p.search(clean) for p in INJECTION_PATTERNS)
