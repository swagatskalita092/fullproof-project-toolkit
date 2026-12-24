"""Permissions and single-use access leases, stored in Postgres (R1).

The failure this guards against: a caller checks a permission, does some
work, then acts on that earlier check, although the permission was revoked in
between.

A check here never returns a plain yes. It returns a lease that works once,
expires after a few seconds, and is cancelled by a revoke. `consume()` is the
only way to use it.

What makes this safe across processes is row locking:

- Issuing a lease locks the permission row (FOR SHARE) until its transaction
  ends. A revoke that arrives in between has to wait, and then sees and
  cancels the new lease. Without that lock, the revoke would miss a lease that
  is not committed yet.
- Consuming is one UPDATE that checks and marks the lease in the same step.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from . import tenancy


@dataclass(frozen=True)
class AccessLease:
    lease_id: str
    tenant_id: str
    user_id: str
    permission: str


# These functions work inside a caller's transaction, so that the change and
# its audit record are saved together or not at all.


def grant(conn, tenant_id: str, user_id: str, permission: str) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO permissions (tenant_id, user_id, permission) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
            (tenant_id, user_id, permission),
        )


def revoke(conn, tenant_id: str, user_id: str, permission: str) -> None:
    key = (tenant_id, user_id, permission)
    with conn.cursor() as cur:
        # Order matters: the DELETE waits for leases being issued right now,
        # so the UPDATE after it can see them.
        cur.execute("DELETE FROM permissions WHERE tenant_id = %s AND user_id = %s AND permission = %s", key)
        cur.execute(
            "UPDATE leases SET cancelled = true "
            "WHERE tenant_id = %s AND user_id = %s AND permission = %s AND NOT consumed",
            key,
        )


def issue_lease(conn, tenant_id: str, user_id: str, permission: str, ttl_seconds: float = 5.0) -> AccessLease | None:
    key = (tenant_id, user_id, permission)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM permissions WHERE tenant_id = %s AND user_id = %s AND permission = %s FOR SHARE", key
        )
        if cur.fetchone() is None:
            return None
        lease = AccessLease(str(uuid.uuid4()), *key)
        # Tidy up old leases. SKIP LOCKED so two requests never wait on each other here.
        cur.execute(
            "DELETE FROM leases WHERE lease_id IN (SELECT lease_id FROM leases "
            "WHERE expires_at < clock_timestamp() - interval '1 hour' FOR UPDATE SKIP LOCKED)"
        )
        cur.execute(
            "INSERT INTO leases (lease_id, tenant_id, user_id, permission, expires_at) "
            "VALUES (%s, %s, %s, %s, clock_timestamp() + %s * interval '1 second')",
            (lease.lease_id, *key, ttl_seconds),
        )
        return lease


def consume_lease(conn, lease: AccessLease) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE leases SET consumed = true WHERE lease_id = %s "
            "AND NOT consumed AND NOT cancelled AND expires_at > clock_timestamp()",
            (lease.lease_id,),
        )
        return cur.rowcount == 1


class PermissionStore:
    """The same operations, each in its own transaction."""

    def grant(self, tenant_id: str, user_id: str, permission: str) -> None:
        with tenancy.connect_as_tenant(tenant_id) as conn:
            grant(conn, tenant_id, user_id, permission)

    def revoke(self, tenant_id: str, user_id: str, permission: str) -> None:
        with tenancy.connect_as_tenant(tenant_id) as conn:
            revoke(conn, tenant_id, user_id, permission)

    def is_granted_unsafe(self, tenant_id: str, user_id: str, permission: str) -> bool:
        """A snapshot. Acting on it later is the bug shown by BrokenAuthz."""
        with tenancy.connect_as_tenant(tenant_id) as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM permissions WHERE tenant_id = %s AND user_id = %s AND permission = %s",
                (tenant_id, user_id, permission),
            )
            return cur.fetchone() is not None


class LeaseAuthorizer:
    def __init__(self, default_ttl_seconds: float = 5.0) -> None:
        self._ttl = default_ttl_seconds

    def check_and_lease(self, tenant_id: str, user_id: str, permission: str) -> AccessLease | None:
        with tenancy.connect_as_tenant(tenant_id) as conn:
            return issue_lease(conn, tenant_id, user_id, permission, self._ttl)

    def consume(self, lease: AccessLease, *, on_mid_consume=None) -> bool:
        """`on_mid_consume` is a test hook that runs inside the transaction,
        just before the deciding UPDATE."""
        with tenancy.connect_as_tenant(lease.tenant_id) as conn:
            if on_mid_consume is not None:
                on_mid_consume()
            return consume_lease(conn, lease)
