"""R2: cross-tenant data leakage must be impossible even from a handler
that forgot its own tenant filter -- enforced a second time at the
database layer via Postgres Row-Level Security, independent of app code.

Requires a real local Postgres instance (see README for
setup). This is deliberately run against the real database, not mocked --
RLS is a database-level guarantee and the whole point is proving it holds
against the database itself, not against a Python stand-in for it.
"""

import pytest

from leaseward import tenancy

TENANT_A = "tenant-a"
TENANT_B = "tenant-b"


@pytest.fixture(autouse=True)
def documents(fresh_schema):
    tenancy.seed_document(TENANT_A, "user-a1", "Tenant A's invoice", "confidential-a")
    tenancy.seed_document(TENANT_B, "user-b1", "Tenant B's invoice", "confidential-b")
    yield


def test_unprotected_table_leaks_across_tenants():
    """The broken baseline: same buggy 'forgot the WHERE clause' handler,
    run against a table with no RLS at all. Must demonstrably leak."""
    tenancy.seed_document_unprotected(TENANT_A, "user-a1", "Tenant A's invoice", "confidential-a")
    tenancy.seed_document_unprotected(TENANT_B, "user-b1", "Tenant B's invoice", "confidential-b")

    import psycopg2

    conn = psycopg2.connect(tenancy.DSN)
    try:
        rows = tenancy.buggy_handler_select_all(conn, table="documents_unprotected")
    finally:
        conn.close()

    tenants_seen = {row[0] for row in rows}
    assert tenants_seen == {TENANT_A, TENANT_B}, (
        "broken baseline should leak both tenants' rows to a single buggy query -- "
        "that's what proves the test actually bites"
    )


def test_rls_protected_table_blocks_leak_from_buggy_handler():
    """The real implementation: the exact same buggy 'forgot the WHERE
    clause' handler code, run against the RLS-protected table through a
    connection scoped to tenant A. Must return only tenant A's rows,
    despite the handler itself applying no filter at all."""
    with tenancy.connect_as_tenant(TENANT_A) as conn:
        rows = tenancy.buggy_handler_select_all(conn, table="documents")

    tenants_seen = {row[0] for row in rows}
    assert tenants_seen == {TENANT_A}, (
        f"RLS should have hidden tenant B's rows from a connection scoped to tenant A; saw {tenants_seen}"
    )
    assert len(rows) == 1


def test_rls_protected_table_blocks_leak_for_the_other_tenant_too():
    """Same buggy handler, scoped to tenant B this time -- must only see
    tenant B's row, confirming this isn't just a one-directional fluke."""
    with tenancy.connect_as_tenant(TENANT_B) as conn:
        rows = tenancy.buggy_handler_select_all(conn, table="documents")

    tenants_seen = {row[0] for row in rows}
    assert tenants_seen == {TENANT_B}
    assert len(rows) == 1


def test_connection_with_no_tenant_context_sees_nothing_not_everything():
    """A connection that never set app.current_tenant at all must fail
    closed (zero rows), not fail open (all rows) -- current_setting(...,
    true) returns NULL when unset, and tenant_id = NULL is never true."""
    import psycopg2

    conn = psycopg2.connect(tenancy.DSN)
    try:
        rows = tenancy.buggy_handler_select_all(conn, table="documents")
    finally:
        conn.close()

    assert rows == [], "an unscoped connection must see zero rows, not a cross-tenant leak"


@pytest.mark.parametrize("table", tenancy.TENANT_TABLES)
def test_the_tables_the_api_uses_are_protected_too(table):
    """RLS first covered only the demo table above, which the API never
    touched. A query without a tenant filter must be safe on the real ones."""
    from leaseward import auditlog, authz

    for tenant in (TENANT_A, TENANT_B):
        with auditlog.audited_transaction(tenant) as tx:
            authz.grant(tx.conn, tenant, "user", "door-1")
            authz.issue_lease(tx.conn, tenant, "user", "door-1")
            tx.log("admin", "grant", "user", "door-1")

    with tenancy.connect_as_tenant(TENANT_A) as conn, conn.cursor() as cur:
        cur.execute(f"SELECT tenant_id FROM {table}")
        assert cur.fetchall() == [(TENANT_A,)]
    with tenancy.connect() as conn, conn.cursor() as cur:
        cur.execute(f"SELECT tenant_id FROM {table}")
        assert cur.fetchall() == []
