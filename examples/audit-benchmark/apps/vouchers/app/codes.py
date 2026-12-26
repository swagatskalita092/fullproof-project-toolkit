"""Card codes: 16 random characters, shown to people in groups of four."""

import secrets

# No 0/O and no 1/I/L, which are easy to mix up on a printed card.
ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
LENGTH = 16


def generate() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(LENGTH))


def normalise(text: str) -> str:
    """The stored form of a code as typed: upper case, no dashes or spaces."""
    return text.replace("-", "").replace(" ", "").upper()


def display(code: str) -> str:
    return "-".join(code[i : i + 4] for i in range(0, len(code), 4))
