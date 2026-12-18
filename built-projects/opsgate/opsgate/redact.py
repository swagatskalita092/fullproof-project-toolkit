"""Regex-based PII redaction, applied before anything is persisted.

Named, honest limitation (see DESIGN.md and RISKS.md): this is pattern
matching, not a full NER model. It will miss PII shapes outside its known
patterns -- a real address written in free text, a name with no other
identifying marker nearby. It is good enough to prove the actual invariant
this project cares about: that the *patterns it does know about* never
reach the trace store unredacted, verified independently by scanning the
raw stored trace, never by trusting this function's own return value.
"""

from __future__ import annotations

import re

_PATTERNS: dict[str, re.Pattern[str]] = {
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "credit_card": re.compile(r"\b(?:\d[ -]?){13,16}\b"),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "phone": re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"),
}


def redact_pii(text: str) -> str:
    """Replace every known PII pattern with a labeled placeholder."""
    redacted = text
    for label, pattern in _PATTERNS.items():
        redacted = pattern.sub(f"[REDACTED_{label.upper()}]", redacted)
    return redacted
