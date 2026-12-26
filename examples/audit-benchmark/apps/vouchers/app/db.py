"""SQLite connection handling and schema."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS shops (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    key_hash TEXT NOT NULL UNIQUE,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shop_id INTEGER NOT NULL REFERENCES shops(id),
    code TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL CHECK (kind IN ('gift_card', 'voucher')),
    initial_cents INTEGER,
    balance_cents INTEGER CHECK (balance_cents >= 0),
    percent INTEGER,
    uses_left INTEGER CHECK (uses_left >= 0),
    expires_at TEXT,
    voided_at TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS cards_by_shop ON cards (shop_id, created_at);
CREATE TABLE IF NOT EXISTS redemptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    card_id INTEGER NOT NULL REFERENCES cards(id),
    order_ref TEXT NOT NULL,
    order_total_cents INTEGER NOT NULL,
    applied_cents INTEGER NOT NULL CHECK (applied_cents > 0),
    refunded_cents INTEGER NOT NULL DEFAULT 0
        CHECK (refunded_cents BETWEEN 0 AND applied_cents),
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS redemptions_by_card ON redemptions (card_id);
CREATE TABLE IF NOT EXISTS idempotency_keys (
    shop_id INTEGER NOT NULL REFERENCES shops(id),
    key TEXT NOT NULL,
    request TEXT NOT NULL,
    response TEXT NOT NULL,
    PRIMARY KEY (shop_id, key)
);
"""


def connect(path: str) -> sqlite3.Connection:
    # A request may be served by more than one worker thread, one after the other.
    conn = sqlite3.connect(path, timeout=15, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path: str) -> None:
    conn = connect(path)
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
    finally:
        conn.close()


@contextmanager
def write_transaction(conn: sqlite3.Connection) -> Iterator[None]:
    """Take the write lock, then commit on success or roll back on any error."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
