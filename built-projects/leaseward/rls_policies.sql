-- Row-Level Security policy enforcing tenant isolation independently of
-- application code. Applied programmatically by leaseward.tenancy.init_schema()
-- at setup time; kept here as the canonical, readable reference.
--
-- FORCE ROW LEVEL SECURITY matters as much as ENABLE: without FORCE, the
-- table owner (the role the app itself typically connects as) is exempt
-- from the policy by default, which would silently defeat the whole
-- defense-in-depth story for any app that connects as its own table owner.

-- Shown for one table. The same three statements are applied to permissions,
-- leases and audit_log, the tables the API uses.

ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON documents
    USING (tenant_id = current_setting('app.current_tenant', true));

-- current_setting(..., true) with missing_ok=true returns NULL rather than
-- erroring when app.current_tenant was never set for the session -- and
-- tenant_id = NULL is never true for any real row, so a connection that
-- forgot to set a tenant context sees zero rows rather than everything.
