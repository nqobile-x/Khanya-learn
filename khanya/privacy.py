"""Strips details that identify people or unlock accounts before text goes to the tutor's AI model.

Pattern matching catches the common shapes, not everything, which is why sending anything to the online
model is also off until the learner turns it on.
"""

from __future__ import annotations

import re

_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"-----BEGIN [A-Z ]{3,40}-----.*?(?:-----END [A-Z ]{3,40}-----|\Z)", re.S), "[private key removed]"),
    (
        re.compile(r"\b(?:gsk_|sk-|sk_live_|sk_test_|ghp_|gho_|github_pat_|xox[abps]-|AKIA|AIza)[A-Za-z0-9_\-]{8,}"),
        "[key removed]",
    ),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}"), "[token removed]"),
    (
        re.compile(
            r"(\b\w{0,20}(?:password|passwd|secret|api[_-]?key|token)\w{0,20}[\"']?\s{0,5}[=:]\s{0,5}[\"'])[^\"'\n]{4,200}([\"'])",
            re.I,
        ),
        r"\1[secret removed]\2",
    ),
    (re.compile(r"(\w{2,12}://[^\s:/@\"']{1,60}:)[^\s@\"'/]{1,100}(@)"), r"\1[secret removed]\2"),
    (re.compile(r"\b[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63}){1,4}\b"), "[email removed]"),
    (re.compile(r"(?<![\d.])(?:\d[ -]?){12}\d(?![\d.])"), "[ID number removed]"),
    (re.compile(r"(?<![\d.])(?:\d[ -]?){13,18}\d(?![\d.])"), "[card number removed]"),
    (re.compile(r"(?<![\d.])(?:\+27|0027|0)[ -]?[1-8]\d[ -]?\d{3}[ -]?\d{4}(?![\d.])"), "[phone number removed]"),
)


def redact(text: str) -> str:
    for pattern, replacement in _RULES:
        text = pattern.sub(replacement, text)
    return text
