"""Pattern-based redaction, applied to every text before it is stored.

It would rather remove too much than too little: any 9 or more digits written
together, or with single separators, are removed, whatever they are. That
also hits long order numbers. It does not find names, street addresses or
short phone numbers (see README.md).
"""

from __future__ import annotations

import re

_SEP = r"[ \t.\-/()]{0,3}"
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("IBAN", re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{2}\d{2}(?:[ -]?[A-Za-z0-9]{4}){2,7}(?:[ -]?[A-Za-z0-9]{1,3})?(?![A-Za-z0-9])")),
    ("SSN", re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")),
    ("NUMBER", re.compile(rf"\+?\(?\d(?:{_SEP}\d){{8,}}")),
]


def redact_pii(text: str) -> str:
    # Half of a broken emoji cannot be stored; replace it instead of failing.
    text = text.encode("utf-8", "replace").decode("utf-8")
    for label, pattern in _PATTERNS:
        text = pattern.sub(f"[REDACTED_{label}]", text)
    return text
