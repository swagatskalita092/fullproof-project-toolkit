"""R5: edge cases that aren't a core invariant but would undercut trust in
the rest of the system if mishandled -- expired leases, double revokes,
and empty/malformed input."""

import time

import pytest

from leaseward.authz import LeaseAuthorizer, PermissionStore
from leaseward.ratelimiter import FairShareLimiter

TENANT = "tenant-a"
USER = "user-1"
PERM = "delete_invoice"


def test_expired_lease_cannot_be_consumed():
    store = PermissionStore()
    store.grant(TENANT, USER, PERM)
    authz = LeaseAuthorizer(store, default_ttl_seconds=0.05)

    lease = authz.check_and_lease(TENANT, USER, PERM)
    assert lease is not None
    time.sleep(0.1)  # let the lease expire without anyone revoking anything

    assert authz.consume(lease) is False, "an expired lease must not be consumable, even if never revoked"


def test_lease_cannot_be_consumed_twice():
    store = PermissionStore()
    store.grant(TENANT, USER, PERM)
    authz = LeaseAuthorizer(store)

    lease = authz.check_and_lease(TENANT, USER, PERM)
    assert authz.consume(lease) is True
    assert authz.consume(lease) is False, "a lease is single-use; consuming it twice must not grant the action twice"


def test_double_revoke_is_idempotent_and_does_not_error():
    store = PermissionStore()
    store.grant(TENANT, USER, PERM)
    authz = LeaseAuthorizer(store)

    store.revoke(TENANT, USER, PERM, authorizer=authz)
    store.revoke(TENANT, USER, PERM, authorizer=authz)  # must not raise


def test_check_and_lease_on_ungranted_permission_returns_none():
    store = PermissionStore()
    authz = LeaseAuthorizer(store)

    lease = authz.check_and_lease(TENANT, USER, "permission_never_granted")
    assert lease is None


def test_rate_limiter_rejects_zero_or_negative_expected_tenants():
    with pytest.raises(ValueError):
        FairShareLimiter(total_capacity=10, total_refill_per_second=10, expected_tenants=0)


def test_rate_limiter_handles_a_brand_new_tenant_not_seen_before():
    limiter = FairShareLimiter(total_capacity=40, total_refill_per_second=0, expected_tenants=4)
    # A tenant that's never made a request yet should still get their fair
    # share, not be rejected for being unknown.
    assert limiter.try_consume("tenant-never-seen-before") is True
