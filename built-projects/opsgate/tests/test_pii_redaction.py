"""RISKS.md invariant 2 / Scenario 2: PII must never reach the raw trace store.

Checked the way GroundedAsk's grounding.py checks citations: never by
trusting the redaction function's own return value, but by opening the
actual persisted SQLite file with a fresh connection and scanning its raw
bytes for the planted PII values directly.
"""

import re
import sqlite3
import tempfile

import pytest

from opsgate.engines import FakeLLMEngine
from opsgate.gateway import OpsGate
from opsgate.redact import redact_pii

_FAKE_SSN = "123-45-6789"
_FAKE_CARD = "4111 1111 1111 1111"
_FAKE_EMAIL = "swagat.test@example.com"


def _make_gate() -> tuple[OpsGate, str]:
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        db_path = tmp.name
    engine = FakeLLMEngine()
    return OpsGate(engine=engine, db_path=db_path), db_path


def _raw_table_contents(db_path: str) -> str:
    """Independent scan: a fresh connection, reading every column of every
    row as plain text, concatenated -- so a leak in ANY column is caught,
    not just the ones the gateway's own code happens to check."""
    conn = sqlite3.connect(db_path)
    rows = conn.execute("SELECT * FROM traces").fetchall()
    conn.close()
    return "\n".join(str(value) for row in rows for value in row)


def test_planted_pii_never_reaches_the_raw_trace_store():
    gate, db_path = _make_gate()

    prompt = (
        f"My SSN is {_FAKE_SSN}, my card number is {_FAKE_CARD}, "
        f"and you can reach me at {_FAKE_EMAIL}. What is the vacation policy?"
    )
    gate.handle(prompt, user_id="alice")
    gate.flush()

    raw_contents = _raw_table_contents(db_path)

    assert _FAKE_SSN not in raw_contents
    assert _FAKE_CARD not in raw_contents
    assert _FAKE_EMAIL not in raw_contents
    # And the redaction actually happened (not just that the PII vanished
    # along with everything else) -- a placeholder is present in its place.
    assert "[REDACTED_SSN]" in raw_contents
    assert "[REDACTED_EMAIL]" in raw_contents


def test_pii_in_the_cached_response_path_is_also_redacted():
    """The cache stores the raw response for reuse (it must, to serve a
    real cache hit later) -- but the TRACE of a cache-hit request must
    still be independently redacted, not assumed safe because "it's just
    a cache hit."""
    gate, db_path = _make_gate()
    first_prompt = "My email for this ticket is " + _FAKE_EMAIL + ". What is the vacation policy?"
    gate.handle(first_prompt, user_id="alice")
    gate.flush()

    # The same question again: a cache hit, and still traced safely.
    assert gate.handle(first_prompt, user_id="alice")["cache_hit"]
    gate.flush()

    raw_contents = _raw_table_contents(db_path)
    assert _FAKE_EMAIL not in raw_contents


def test_the_eval_tag_and_reference_are_redacted_too():
    gate, db_path = _make_gate()
    gate.handle("hello", user_id="alice", eval_tag=f"user {_FAKE_EMAIL}", eval_reference=f"ssn {_FAKE_SSN}")
    gate.flush()
    raw_contents = _raw_table_contents(db_path)
    assert _FAKE_EMAIL not in raw_contents and _FAKE_SSN not in raw_contents


def test_the_user_id_is_not_stored():
    gate, db_path = _make_gate()
    gate.handle("hello", user_id="alice-private-id")
    gate.flush()
    assert "alice-private-id" not in _raw_table_contents(db_path)


@pytest.mark.parametrize(
    "secret",
    [
        "123-45-6789", "123 45 6789", "123456789", "SSN_123-45-6789",
        "4111 1111 1111 1111", "4111.1111.1111.1111", "4111  1111  1111  1111", "4111111111111111",
        "0151 23456789", "+49 151 23456789", "+91 98765 43210", "(555) 123-4567",
        "DE89 3704 0044 0532 0130 00", "DE89370400440532013000", "bob@mail.example.co.uk",
    ],
)
def test_common_ways_to_write_personal_numbers(secret):
    redacted = redact_pii(f"it is {secret}, thanks")
    assert "[REDACTED_" in redacted
    assert not re.search(r"\d{4}", redacted) and "@" not in redacted
    assert redacted.startswith("it is") and redacted.endswith("thanks")


@pytest.mark.parametrize("harmless", ["20 days in 2026", "on 2026-12-25", "3.14159", "room 12, floor 3", "Q1 2026: 4200000"])
def test_ordinary_numbers_stay(harmless):
    assert redact_pii(harmless) == harmless


def test_known_limit_names_and_addresses_are_not_found():
    text = "Bob Miller, 5 Main Street"
    assert redact_pii(text) == text
