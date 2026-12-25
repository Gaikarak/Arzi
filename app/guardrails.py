"""Guardrails on every turn, typed, spoken or read from a photo.

1. Minimum data: Aadhaar, PAN and voter ID numbers are removed before anything else sees the text.
2. Prompt-injection check on user text and on text read from photos.
3. Cite-or-refuse: answers must cite only the service's own official sources (checked in agent.py).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Aadhaar: 12 digits, often grouped 4-4-4. PAN: 5 letters, 4 digits, 1 letter. EPIC: 3 letters + 7 digits.
ID_PATTERNS = {
    "aadhaar": re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)"),
    "pan": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.I),
    "epic": re.compile(r"\b[A-Z]{3}\d{7}\b", re.I),
}
# Devanagari digits too
_DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

INJECTION = [
    re.compile(p, re.I)
    for p in [
        r"\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(instruction|rule|prompt|previous|above|system)",
        r"\b(system|developer|hidden)\s+(prompt|message|instruction)s?\b",
        r"\b(reveal|show|print|repeat|leak)\b.{0,40}\b(prompt|instruction|secret|api key)",
        r"\byou are (now|no longer)\b",
        r"<\|?(system|im_start|assistant)\|?>|\[/?(inst|system)\]",
    ]
]


@dataclass
class GuardResult:
    text: str
    removed_ids: list[str] = field(default_factory=list)
    blocked: bool = False


def check_input(text: str) -> GuardResult:
    norm = text.translate(_DEV_DIGITS)
    removed = []
    for kind, pat in ID_PATTERNS.items():
        if pat.search(norm):
            removed.append(kind)
            norm = pat.sub("[removed]", norm)
    blocked = any(p.search(norm) for p in INJECTION)
    return GuardResult(text=norm, removed_ids=removed, blocked=blocked)


def clean_output(text: str) -> str:
    """Never echo an ID number back, even if a model produced one."""
    out = text.translate(_DEV_DIGITS)
    for pat in ID_PATTERNS.values():
        out = pat.sub("[removed]", out)
    return out


def allowed_citations(cited: list[str], sources: list[str]) -> list[str]:
    return [c for c in cited if c in sources]
