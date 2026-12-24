"""R1: a permission check must never race its own revocation.

Both tests model the same real scenario -- a revoke lands in the gap
between "decide this is allowed" and "actually perform the action" -- with
two different mechanisms:

1. A deterministic, explicitly-sequenced interleaving (no real threads):
   proves the *protocol* is correct regardless of timing.
2. A genuine two-thread concurrency test with a real race window (one
   thread performing the action, another thread revoking mid-flight):
   proves it also holds under actual concurrent execution, not just
   the sequenced model.

Both must show BrokenAuthz letting the revoked action through, and both
must show LeaseAuthorizer correctly blocking it.
"""

import threading
import time

import pytest

from leaseward import authz as authz_module
from leaseward import tenancy
from leaseward.authz import LeaseAuthorizer, PermissionStore
from leaseward.baselines import BrokenAuthz

TENANT = "tenant-a"
USER = "user-1"
PERM = "delete_invoice"

pytestmark = pytest.mark.usefixtures("fresh_schema")


def test_broken_authz_lets_revoked_action_through_sequenced():
    store = PermissionStore()
    store.grant(TENANT, USER, PERM)
    broken = BrokenAuthz(store)

    # Caller checks, gets a green light...
    decision = broken.check(TENANT, USER, PERM)
    assert decision is True

    # ...then something else revokes the permission in the gap before the
    # caller actually acts (e.g. the check happened, then the caller did
    # some unrelated I/O, during which an admin revoked access)...
    store.revoke(TENANT, USER, PERM)

    # ...and the caller acts anyway, because nothing re-validated.
    performed = broken.act_on_cached_decision(decision)
    assert performed is True, "broken baseline should (incorrectly) let the revoked action through"


def test_lease_authorizer_blocks_revoked_action_sequenced():
    store = PermissionStore()
    store.grant(TENANT, USER, PERM)
    authz = LeaseAuthorizer()

    lease = authz.check_and_lease(TENANT, USER, PERM)
    assert lease is not None

    # Same race window: revoke lands after the lease was issued, before
    # it's consumed.
    store.revoke(TENANT, USER, PERM)

    allowed = authz.consume(lease)
    assert allowed is False, "a lease must be invalidated by a revoke that happens before it's consumed"


def test_lease_authorizer_blocks_revoke_during_real_concurrent_consume():
    """Genuine two-thread race: thread A is mid-way through consume() --
    past the point where it read the lease's state -- when thread B's
    revoke() fires. The lease must still end up invalidated and consume()
    must still return False, because consume() checks invalidation again,
    atomically, right before committing the decision -- not just once at
    the start.
    """
    store = PermissionStore()
    store.grant(TENANT, USER, PERM)
    authz = LeaseAuthorizer()
    lease = authz.check_and_lease(TENANT, USER, PERM)
    assert lease is not None

    revoke_fired = threading.Event()
    consume_may_finish = threading.Event()

    def mid_consume_hook():
        # Signal the revoking thread to go, then wait for it to actually
        # finish revoking before letting consume() proceed to its final
        # (locked) check. This forces the race window open wide enough
        # to be deterministic instead of relying on raw thread-timing luck.
        revoke_fired.set()
        consume_may_finish.wait(timeout=2.0)

    result = {}

    def consumer_thread():
        result["allowed"] = authz.consume(lease, on_mid_consume=mid_consume_hook)

    def revoker_thread():
        revoke_fired.wait(timeout=2.0)
        store.revoke(TENANT, USER, PERM)
        consume_may_finish.set()

    t1 = threading.Thread(target=consumer_thread)
    t2 = threading.Thread(target=revoker_thread)
    t1.start()
    t2.start()
    t1.join(timeout=3.0)
    t2.join(timeout=3.0)

    assert result.get("allowed") is False, (
        "a revoke that completes before consume() commits must block the action, "
        "even when the revoke happens on another thread mid-consume"
    )


def test_broken_authz_naive_concurrency_race_actually_happens():
    """Show the broken pattern failing under genuine concurrency too, not
    just the sequenced model: a decision cached before a concurrent revoke
    is honored anyway, because nothing re-checks."""
    store = PermissionStore()
    store.grant(TENANT, USER, PERM)
    broken = BrokenAuthz(store)

    decision = broken.check(TENANT, USER, PERM)

    def revoker():
        time.sleep(0.05)
        store.revoke(TENANT, USER, PERM)

    t = threading.Thread(target=revoker)
    t.start()
    time.sleep(0.2)  # the "unrelated work" window the cached decision survives
    t.join()

    performed = broken.act_on_cached_decision(decision)
    assert performed is True, "cached decision survives a concurrent revoke in the broken baseline -- that's the bug"
    assert store.is_granted_unsafe(TENANT, USER, PERM) is False, "permission really was revoked by the time the action ran"


def test_revoke_waits_for_a_lease_that_is_not_committed_yet():
    """The race a database adds. A lease is being issued, but its transaction
    is still open, so a revoke running now cannot see it. Without the FOR
    SHARE lock the revoke would finish first and the lease would stay valid.
    """
    store = PermissionStore()
    store.grant(TENANT, USER, PERM)
    revoked = threading.Event()

    def revoker():
        store.revoke(TENANT, USER, PERM)
        revoked.set()

    t = threading.Thread(target=revoker)
    with tenancy.connect_as_tenant(TENANT) as conn:
        lease = authz_module.issue_lease(conn, TENANT, USER, PERM)
        t.start()
        assert not revoked.wait(timeout=0.5), "the revoke must wait while a lease is being issued"
    t.join(timeout=5.0)
    assert revoked.is_set()
    assert LeaseAuthorizer().consume(lease) is False


def test_only_one_of_many_parallel_uses_of_a_lease_wins():
    store = PermissionStore()
    store.grant(TENANT, USER, PERM)
    authz = LeaseAuthorizer()
    lease = authz.check_and_lease(TENANT, USER, PERM)
    barrier = threading.Barrier(8)
    results = []

    def use():
        barrier.wait()
        results.append(authz.consume(lease))

    threads = [threading.Thread(target=use) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == [False] * 7 + [True]
