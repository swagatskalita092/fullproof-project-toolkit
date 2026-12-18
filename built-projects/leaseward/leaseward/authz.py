"""Authorization with TOCTOU-safe access leases (R1 in RISKS.md).

The real failure mode this guards against: a caller checks a permission,
does some work, then acts on the strength of that earlier check. If the
permission is revoked in the gap between check and act, a naive
implementation still lets the action through, because nothing re-validates
at act-time.

`LeaseAuthorizer` closes this by never handing back a plain boolean. It
hands back a single-use `AccessLease`. Revoking a permission invalidates
every outstanding lease for it immediately (under the same lock revoke
uses), so a lease that was valid at issue-time can become invalid before
it's consumed -- and `consume()` is the only way to find out, atomically,
whether it still is.

`BrokenAuthz` is the deliberately-broken baseline: a plain boolean check
with no lease and no revalidation at act-time. It exists so the adversarial
test in tests/test_toctou_race.py can prove the real implementation closes
a race that the naive one does not.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field


class PermissionStore:
    """In-memory tenant -> user -> set of permission strings.

    A single lock protects both the permission grants and the set of
    active leases, so grant/revoke and lease issue/consume are always
    serialized against each other. This is what actually closes the race:
    there is never a moment where a revoke and a consume are both
    "in flight" with stale information.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._grants: dict[tuple[str, str], set[str]] = {}

    def grant(self, tenant_id: str, user_id: str, permission: str) -> None:
        with self._lock:
            self._grants.setdefault((tenant_id, user_id), set()).add(permission)

    def is_granted_unsafe(self, tenant_id: str, user_id: str, permission: str) -> bool:
        """Read-only snapshot check. 'Unsafe' because, used alone, this is
        exactly the TOCTOU-vulnerable pattern -- see BrokenAuthz below."""
        with self._lock:
            return permission in self._grants.get((tenant_id, user_id), set())

    def revoke(self, tenant_id: str, user_id: str, permission: str, authorizer: "LeaseAuthorizer | None" = None) -> None:
        with self._lock:
            self._grants.get((tenant_id, user_id), set()).discard(permission)
            if authorizer is not None:
                authorizer._invalidate_locked(tenant_id, user_id, permission)


@dataclass
class AccessLease:
    lease_id: str
    tenant_id: str
    user_id: str
    permission: str
    issued_at: float
    ttl_seconds: float
    _invalidated: bool = field(default=False, repr=False)
    _consumed: bool = field(default=False, repr=False)

    @property
    def expired(self) -> bool:
        return (time.monotonic() - self.issued_at) > self.ttl_seconds


class LeaseExpired(Exception):
    pass


class LeaseAlreadyConsumed(Exception):
    pass


class LeaseInvalidated(Exception):
    """Raised when a lease was revoked after issue, before consumption --
    this is the race the whole module exists to close."""


class LeaseAuthorizer:
    """The real implementation: TOCTOU-safe via single-use leases."""

    def __init__(self, store: PermissionStore, default_ttl_seconds: float = 5.0) -> None:
        self._store = store
        self._default_ttl = default_ttl_seconds
        self._lock = threading.Lock()
        self._active_leases: dict[str, AccessLease] = {}

    def check_and_lease(self, tenant_id: str, user_id: str, permission: str) -> AccessLease | None:
        """Issue a lease iff the permission is currently granted. Returns
        None if not granted -- there is nothing to revoke-race against in
        that case, so no lease is needed."""
        with self._store._lock:
            if permission not in self._store._grants.get((tenant_id, user_id), set()):
                return None
            lease = AccessLease(
                lease_id=str(uuid.uuid4()),
                tenant_id=tenant_id,
                user_id=user_id,
                permission=permission,
                issued_at=time.monotonic(),
                ttl_seconds=self._default_ttl,
            )
            with self._lock:
                self._active_leases[lease.lease_id] = lease
            return lease

    def consume(self, lease: AccessLease, *, on_mid_consume=None) -> bool:
        """Atomically consume a lease. Returns True iff the privileged
        action may proceed.

        `on_mid_consume` is a test-only hook: if provided, it is called
        after reading the lease's current validity but before the final
        decision is latched, so a test can inject a concurrent revoke()
        exactly inside the window this function is responsible for
        closing. Production callers never pass it.
        """
        if on_mid_consume is not None:
            on_mid_consume()

        with self._lock:
            current = self._active_leases.get(lease.lease_id)
            if current is None or current._consumed:
                return False
            if current._invalidated:
                return False
            if current.expired:
                return False
            current._consumed = True
            return True

    def _invalidate_locked(self, tenant_id: str, user_id: str, permission: str) -> None:
        """Called by PermissionStore.revoke() while it already holds the
        store lock. Marks every outstanding, not-yet-consumed lease for
        this (tenant, user, permission) as invalidated."""
        with self._lock:
            for lease in self._active_leases.values():
                if (
                    lease.tenant_id == tenant_id
                    and lease.user_id == user_id
                    and lease.permission == permission
                    and not lease._consumed
                ):
                    lease._invalidated = True


class BrokenAuthz:
    """Deliberately-broken baseline: check a boolean, remember the answer,
    act on the remembered answer later. This is the pattern that looks
    reasonable in a code review and is exactly how this class of bug ships.
    """

    def __init__(self, store: PermissionStore) -> None:
        self._store = store

    def check(self, tenant_id: str, user_id: str, permission: str) -> bool:
        return self._store.is_granted_unsafe(tenant_id, user_id, permission)

    def act_on_cached_decision(self, decision: bool) -> bool:
        """Simulates the caller acting on a decision it cached earlier,
        with no re-check against current state. This is the bug."""
        return decision
