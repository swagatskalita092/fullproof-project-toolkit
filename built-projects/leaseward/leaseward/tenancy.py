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

SCHEMA_SQL = """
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


def reset_schema() -> None:
    """Rebuild the demo table + RLS policy from scratch. Uses a superuser-
    style connection (table owner) since DDL and policy creation aren't
    things the app's own tenant-scoped role should be doing at runtime."""
    conn = psycopg2.connect(DSN)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(SCHEMA_SQL)
    conn.close()


@contextmanager
def connect_as_tenant(tenant_id: str):
    """A connection scoped to one tenant for the lifetime of this
    context manager. Every query run through this connection is subject
    to the RLS policy keyed on app.current_tenant -- including a query
    that forgets to filter by tenant_id itself."""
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
