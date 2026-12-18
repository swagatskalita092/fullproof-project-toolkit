"""R4: no single tenant should be able to starve others sharing a
rate-limited resource pool.

Real adversarial load: one tenant bursts far beyond any reasonable share
while three other tenants send steady, modest traffic. The broken global
bucket must let the burst tenant starve the others; the fair-share limiter
must not.
"""

from leaseward.ratelimiter import BrokenLimiter, FairShareLimiter

NOISY = "tenant-noisy"
QUIET_TENANTS = ["tenant-quiet-1", "tenant-quiet-2", "tenant-quiet-3"]


def _simulate_burst_then_quiet_traffic(limiter, noisy_requests: int, quiet_requests_each: int):
    """Fire the noisy tenant's whole burst first (consuming as much of the
    pool as the limiter will give it), then see how much of their own
    traffic each quiet tenant can still get through."""
    noisy_allowed = sum(1 for _ in range(noisy_requests) if limiter.try_consume(NOISY))

    quiet_allowed = {}
    for tenant in QUIET_TENANTS:
        quiet_allowed[tenant] = sum(1 for _ in range(quiet_requests_each) if limiter.try_consume(tenant))

    return noisy_allowed, quiet_allowed


def test_broken_global_limiter_lets_noisy_tenant_starve_others():
    # One shared pool of 40 tokens total, no per-tenant accounting at all.
    limiter = BrokenLimiter(capacity=40, refill_per_second=0)

    noisy_allowed, quiet_allowed = _simulate_burst_then_quiet_traffic(
        limiter, noisy_requests=100, quiet_requests_each=10
    )

    assert noisy_allowed >= 35, "the noisy tenant should have consumed nearly the entire shared pool"
    total_quiet_allowed = sum(quiet_allowed.values())
    assert total_quiet_allowed <= 5, (
        f"broken limiter should leave almost nothing for the quiet tenants after the burst, got {quiet_allowed}"
    )


def test_fair_share_limiter_guarantees_each_tenant_a_floor():
    # Same total pool (40 tokens), but split fairly across 4 tenants
    # (1 noisy + 3 quiet) -- each gets a guaranteed 10-token floor that
    # nobody else can touch.
    limiter = FairShareLimiter(total_capacity=40, total_refill_per_second=0, expected_tenants=4)

    noisy_allowed, quiet_allowed = _simulate_burst_then_quiet_traffic(
        limiter, noisy_requests=100, quiet_requests_each=10
    )

    # The noisy tenant can burst their own bucket dry, but no further --
    # they cannot touch anyone else's allocation.
    assert noisy_allowed == 10, f"noisy tenant should be capped at their own 10-token bucket, got {noisy_allowed}"

    for tenant, allowed in quiet_allowed.items():
        assert allowed == 10, (
            f"{tenant} should get their full 10-request allocation regardless of the noisy tenant's burst, got {allowed}"
        )


def test_fair_share_limiter_refills_independently_per_tenant():
    """A tenant's bucket refilling over time must not be affected by
    another tenant's consumption -- refill rate is per-tenant, not drawn
    from a shared counter."""
    import time

    limiter = FairShareLimiter(total_capacity=40, total_refill_per_second=40, expected_tenants=4)
    # refill_per_second per tenant = 10/sec, capacity per tenant = 10

    # Noisy tenant drains their bucket completely.
    for _ in range(10):
        assert limiter.try_consume(NOISY) is True
    assert limiter.try_consume(NOISY) is False  # drained

    # A quiet tenant, untouched, should still have their full bucket --
    # unaffected by the noisy tenant's activity.
    for _ in range(10):
        assert limiter.try_consume("tenant-quiet-1") is True

    # After waiting past one full refill interval, the noisy tenant's own
    # bucket should have refilled on its own schedule.
    time.sleep(1.1)
    assert limiter.try_consume(NOISY) is True
