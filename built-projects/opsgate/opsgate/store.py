"""SQLite-backed trace store.

Single file, no server dependency (see DESIGN.md -- an explicit v1
non-goal is horizontal scale, not an oversight). Every write here happens
*after* redaction -- this module never receives, and therefore never has
the chance to persist, an unredacted request or response.
"""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass


_SCHEMA = """
CREATE TABLE IF NOT EXISTS traces (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp REAL NOT NULL,
    redacted_prompt TEXT NOT NULL,
    redacted_response TEXT NOT NULL,
    cache_hit INTEGER NOT NULL,
    tokens_in INTEGER NOT NULL,
    tokens_out INTEGER NOT NULL,
    latency_ms REAL NOT NULL,
    cost_estimate REAL NOT NULL,
    eval_tag TEXT,
    eval_score REAL,
    eval_pass INTEGER,
    redacted_reference TEXT,
    error TEXT
);
"""


@dataclass
class TraceRecord:
    redacted_prompt: str
    redacted_response: str
    cache_hit: bool
    tokens_in: int
    tokens_out: int
    latency_ms: float
    cost_estimate: float
    eval_tag: str | None = None
    eval_score: float | None = None
    eval_pass: bool | None = None
    redacted_reference: str | None = None
    error: str | None = None


class TraceStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        with self._connect() as conn:
            conn.execute(_SCHEMA)
            columns = {row[1] for row in conn.execute("PRAGMA table_info(traces)")}
            for column in ("redacted_reference", "error"):  # files from before 0.2
                if column not in columns:
                    conn.execute(f"ALTER TABLE traces ADD COLUMN {column} TEXT")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def write(self, record: TraceRecord) -> int:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO traces (
                    timestamp, redacted_prompt, redacted_response, cache_hit,
                    tokens_in, tokens_out, latency_ms, cost_estimate,
                    eval_tag, eval_score, eval_pass, redacted_reference, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    time.time(),
                    record.redacted_prompt,
                    record.redacted_response,
                    int(record.cache_hit),
                    record.tokens_in,
                    record.tokens_out,
                    record.latency_ms,
                    record.cost_estimate,
                    record.eval_tag,
                    record.eval_score,
                    None if record.eval_pass is None else int(record.eval_pass),
                    record.redacted_reference,
                    record.error,
                ),
            )
            return cursor.lastrowid

    def all_traces(self) -> list[sqlite3.Row]:
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            return conn.execute("SELECT * FROM traces ORDER BY id").fetchall()

    def dashboard_summary(self) -> dict:
        """Aggregate numbers for the CLI dashboard.

        Deliberately NOT what RISKS.md's aggregation-correctness test
        trusts -- that test independently recomputes the same numbers
        straight from the raw table with its own query, so a bug here
        can't hide behind this function checking its own work.
        """
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_requests,
                    SUM(cache_hit) AS cache_hits,
                    SUM(cost_estimate) AS total_cost,
                    AVG(latency_ms) AS avg_latency_ms,
                    SUM(CASE WHEN eval_pass IS NOT NULL THEN 1 ELSE 0 END) AS evaluated,
                    SUM(CASE WHEN eval_pass = 0 THEN 1 ELSE 0 END) AS eval_failures,
                    SUM(CASE WHEN error IS NOT NULL THEN 1 ELSE 0 END) AS errors
                FROM traces
                """
            ).fetchone()
        total = row[0] or 0
        hits = row[1] or 0
        return {
            "total_requests": total,
            "cache_hits": hits,
            "cache_hit_rate": (hits / total) if total else 0.0,
            "total_cost": row[2] or 0.0,
            "avg_latency_ms": row[3] or 0.0,
            "evaluated": row[4] or 0,
            "eval_failures": row[5] or 0,
            "errors": row[6] or 0,
        }
