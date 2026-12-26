"""SQLite access: schema, connections and transactions."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import Request

SCHEMA = """
CREATE TABLE IF NOT EXISTS companies (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id),
    name       TEXT NOT NULL,
    email      TEXT NOT NULL,
    role       TEXT NOT NULL CHECK (role IN ('admin', 'member')),
    key_hash   TEXT NOT NULL UNIQUE,
    active     INTEGER NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX IF NOT EXISTS users_active_email
    ON users (company_id, email) WHERE active = 1;

CREATE TABLE IF NOT EXISTS rooms (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id),
    name       TEXT NOT NULL COLLATE NOCASE,
    capacity   INTEGER NOT NULL CHECK (capacity > 0),
    timezone   TEXT NOT NULL,
    active     INTEGER NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX IF NOT EXISTS rooms_active_name
    ON rooms (company_id, name) WHERE active = 1;

CREATE TABLE IF NOT EXISTS series (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id),
    owner_id   INTEGER NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bookings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id),
    room_id    INTEGER NOT NULL REFERENCES rooms(id),
    owner_id   INTEGER NOT NULL REFERENCES users(id),
    series_id  INTEGER REFERENCES series(id),
    title      TEXT NOT NULL,
    attendees  INTEGER NOT NULL CHECK (attendees > 0),
    start_at   TEXT NOT NULL,
    end_at     TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'confirmed'
               CHECK (status IN ('confirmed', 'cancelled')),
    CHECK (end_at > start_at)
);
CREATE INDEX IF NOT EXISTS bookings_room_time ON bookings (room_id, start_at);
CREATE INDEX IF NOT EXISTS bookings_company_time ON bookings (company_id, start_at);
"""


def connect(path: str) -> sqlite3.Connection:
    """Open a connection in autocommit mode; writes go through `transaction`."""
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
def transaction(conn: sqlite3.Connection) -> Iterator[None]:
    """Run a block as one write transaction, holding SQLite's write lock throughout."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


def get_conn(request: Request) -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one connection per request."""
    conn = connect(request.app.state.db_path)
    try:
        yield conn
    finally:
        conn.close()
