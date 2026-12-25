"""Invariant 6: errors are visible, and every request leaves a trace."""

import logging
import sqlite3

import pytest

from opsgate.engines import FakeLLMEngine
from opsgate.gateway import OpsGate

USER = "alice"


class FailingEngine:
    def generate(self, prompt):
        raise ConnectionError(f"could not send: {prompt}")


@pytest.fixture
def db(tmp_path):
    return str(tmp_path / "traces.db")


@pytest.mark.parametrize("prompt", ["", "word " * 50_000, "broken \ud83d emoji", "\x00"])
def test_odd_prompts_are_answered_and_traced(db, prompt):
    gate = OpsGate(FakeLLMEngine(), db)
    assert isinstance(gate.handle(prompt, user_id=USER)["response"], str)
    summary = gate.dashboard()
    assert (summary["total_requests"], summary["lost_traces"]) == (1, 0)


@pytest.mark.parametrize("prompt", [None, 5, b"bytes"])
def test_a_prompt_that_is_not_text_is_refused(db, prompt):
    with pytest.raises(TypeError):
        OpsGate(FakeLLMEngine(), db).handle(prompt, user_id=USER)


def test_an_engine_error_reaches_the_caller_and_the_trace(db):
    gate = OpsGate(FailingEngine(), db)
    with pytest.raises(ConnectionError):
        gate.handle("my email is bob@example.com", user_id=USER)
    assert gate.dashboard()["errors"] == 1
    row = gate.store.all_traces()[0]
    assert row["error"] == "ConnectionError"
    assert "bob@example.com" not in str(tuple(row))
    assert len(gate.cache) == 0


def test_a_lost_trace_is_logged_and_counted(db, caplog):
    gate = OpsGate(FakeLLMEngine(), db)
    with sqlite3.connect(db) as conn:
        conn.execute("DROP TABLE traces")
    with caplog.at_level(logging.ERROR, logger="opsgate"):
        assert gate.handle("hello", user_id=USER)["response"]
        gate.flush()
    assert gate.lost_traces == 1
    assert "could not be written" in caplog.text


def test_finished_writes_are_not_kept(db):
    gate = OpsGate(FakeLLMEngine(), db)
    for i in range(50):
        gate.handle(f"question {i}", user_id=USER)
    gate.flush()
    assert not gate._pending


def test_a_trace_file_from_the_first_version_still_works(db):
    with sqlite3.connect(db) as conn:
        conn.execute(
            "CREATE TABLE traces (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp REAL NOT NULL, "
            "redacted_prompt TEXT NOT NULL, redacted_response TEXT NOT NULL, cache_hit INTEGER NOT NULL, "
            "tokens_in INTEGER NOT NULL, tokens_out INTEGER NOT NULL, latency_ms REAL NOT NULL, "
            "cost_estimate REAL NOT NULL, eval_tag TEXT, eval_score REAL, eval_pass INTEGER)"
        )
        conn.execute("INSERT INTO traces VALUES (1, 0, 'p', 'r', 0, 1, 1, 1.0, 0.0, 't', 1.0, 1)")
    gate = OpsGate(FakeLLMEngine(), db)
    gate.handle("hello", user_id=USER)
    assert gate.dashboard()["total_requests"] == 2
