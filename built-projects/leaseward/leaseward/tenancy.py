"""Tenant-scoped Postgres connections and schema setup (R2 in RISKS.md).

The defense-in-depth story: app-layer code is expected to filter by
tenant_id, but Row-Level Security (RLS) policies in Postgres enforce the
same boundary a second time, independent of whatever the application code
does or forgets to do. `connect_as_tenant()` sets a session variable that
the RLS policies key off of; a handler that forgets its own WHERE clause
still can't see another tenant's rows, because the database itself won't
return them.
"""

from __future__ import annotations

import os
from contextlib import contextmanager

import psycopg2

DSN = os.environ.get("LEASEWARD_DSN", "dbname=leaseward user=leaseward password=leaseward_test_pw host=localhost")

# The tables the API uses. Safe to run again: it never drops data.
CORE_SQL = """
CREATE TABLE IF NOT EXISTS users (
    tenant_id TEXT NOT NULL CHECK (tenant_id <> ''),
    user_id TEXT NOT NULL CHECK (user_id <> ''),
    role TEXT NOT NULL CHECK (role IN ('admin', 'member')),
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, user_id)
);
CREATE TABLE IF NOT EXISTS permissions (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    permission TEXT NOT NULL,
    PRIMARY KEY (tenant_id, user_id, permission)
);
CREATE TABLE IF NOT EXISTS leases (
    lease_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    permission TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    consumed BOOLEAN NOT NULL DEFAULT false,
    cancelled BOOLEAN NOT NULL DEFAULT false
);
CREATE TABLE IF NOT EXISTS audit_log (
    tenant_id TEXT NOT NULL,
    seq BIGINT NOT NULL,
    actor TEXT NOT NULL,
    event TEXT NOT NULL,
    user_id TEXT NOT NULL,
    permission TEXT NOT NULL,
    created_at TEXT NOT NULL,
    prev_hash TEXT NOT NULL,
    record_hash TEXT NOT NULL,
    PRIMARY KEY (tenant_id, seq)
);
"""

# `users` is not in this list: a token has to be looked up before the tenant
# is known.
TENANT_TABLES = ("permissions", "leases", "audit_log")

DEMO_SQL = """
DROP TABLE IF EXISTS documents;
CREATE TABLE documents (
    id SERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    owner_user_id TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL
);

ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_isolation ON documents;
CREATE POLICY tenant_isolation ON documents
    USING (tenant_id = current_setting('app.current_tenant', true));

-- Identical schema, deliberately WITHOUT row-level security, so the
-- adversarial test can demonstrate what "app-layer filtering only" looks
-- like when a handler forgets its own WHERE clause -- this table exists
-- purely to prove the broken baseline actually leaks, nothing more.
DROP TABLE IF EXISTS documents_unprotected;
CREATE TABLE documents_unprotected (
    id SERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    owner_user_id TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL
);
"""


@contextmanager
def connect():
    """One transaction with no tenant set. Tenant tables look empty from here."""
    conn = psycopg2.connect(DSN)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def check_role() -> None:
    """Superusers and BYPASSRLS roles skip Row-Level Security, even FORCE."""
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = current_user")
        if cur.fetchone()[0]:
            raise RuntimeError("the database user skips Row-Level Security; use a normal role")


def init_schema() -> None:
    """Create what is missing. Existing data stays."""
    check_role()
    with connect() as conn, conn.cursor() as cur:
        cur.execute(CORE_SQL)
        for table in TENANT_TABLES:
            cur.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            cur.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            cur.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {table}")
            cur.execute(
                f"CREATE POLICY tenant_isolation ON {table} "
                "USING (tenant_id = current_setting('app.current_tenant', true))"
            )


def reset_schema() -> None:
    """For tests only: DELETES everything and rebuilds it."""
    with connect() as conn, conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS users, permissions, leases, audit_log")
        cur.execute(DEMO_SQL)
    init_schema()


@contextmanager
def connect_as_tenant(tenant_id: str):
    """A connection scoped to one tenant for the lifetime of this
    context manager. Every query run through this connection is subject
    to the RLS policy keyed on app.current_tenant -- including a query
    that forgets to filter by tenant_id itself."""
    if not tenant_id:
        raise ValueError("tenant must not be empty")
    conn = psycopg2.connect(DSN)
    try:
        with conn.cursor() as cur:
            cur.execute("SET app.current_tenant = %s", (tenant_id,))
        yield conn
        conn.commit()
    finally:
        conn.close()


def seed_document(tenant_id: str, owner_user_id: str, title: str, body: str) -> int:
    """Seed one row as that tenant (via connect_as_tenant), so fixture data
    goes through the exact same RLS-governed path real writes would --
    there's no separate RLS-bypassing seed path to accidentally rely on."""
    with connect_as_tenant(tenant_id) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO documents (tenant_id, owner_user_id, title, body) VALUES (%s, %s, %s, %s) RETURNING id",
                (tenant_id, owner_user_id, title, body),
            )
            return cur.fetchone()[0]


def seed_document_unprotected(tenant_id: str, owner_user_id: str, title: str, body: str) -> int:
    """Seed into the deliberately-unprotected comparison table. No tenant
    context needed since this table has no RLS policy at all."""
    conn = psycopg2.connect(DSN)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO documents_unprotected (tenant_id, owner_user_id, title, body) VALUES (%s, %s, %s, %s) RETURNING id",
                (tenant_id, owner_user_id, title, body),
            )
            row_id = cur.fetchone()[0]
        conn.commit()
        return row_id
    finally:
        conn.close()


def buggy_handler_select_all(conn, table: str = "documents") -> list[tuple]:
    """The deliberately-broken handler: a developer who forgot the
    tenant_id filter. Run against `documents` (RLS-protected), this must
    still only return the calling connection's own tenant's rows. Run
    against `documents_unprotected`, it returns everyone's."""
    with conn.cursor() as cur:
        cur.execute(f"SELECT tenant_id, title FROM {table}")
        return cur.fetchall()
