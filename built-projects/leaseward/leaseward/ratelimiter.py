"""Fair-share rate limiting across tenants (R4 in RISKS.md).

The failure mode this guards against: a single global rate limit (e.g. "N
requests/sec for the whole service") is trivial to build and trivial for
one noisy or abusive tenant to exhaust, starving every other tenant
sharing the pool -- not a security bug, but a real availability/fairness
failure.

`FairShareLimiter` gives every tenant a guaranteed floor of the shared
capacity, drawn from per-tenant token buckets, so no single tenant's burst
can push another tenant's throughput below their fair share.

`BrokenLimiter` is the deliberately-broken baseline: one global bucket
shared by everyone, which is exactly what "just rate-limit the service"
naively becomes.
"""

from __future__ import annotations

import threading
import time


class TokenBucket:
    def __init__(self, capacity: float, refill_per_second: float) -> None:
        self.capacity = capacity
        self.refill_per_second = refill_per_second
        self._tokens = capacity
        self._last_refill = time.monotonic()
        self._lock = threading.Lock()

    def try_consume(self, cost: float = 1.0) -> bool:
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_refill
            self._tokens = min(self.capacity, self._tokens + elapsed * self.refill_per_second)
            self._last_refill = now
            if self._tokens >= cost:
                self._tokens -= cost
                return True
            return False


class BrokenLimiter:
    """One global bucket. Whoever gets there first (or bursts hardest)
    consumes the shared capacity; there is no notion of 'tenant' at all."""

    def __init__(self, capacity: float, refill_per_second: float) -> None:
        self._bucket = TokenBucket(capacity, refill_per_second)

    def try_consume(self, tenant_id: str, cost: float = 1.0) -> bool:
        return self._bucket.try_consume(cost)


class FairShareLimiter:
    """Per-tenant buckets, each sized as a guaranteed floor of the total
    pool capacity. A tenant can never be starved below their own bucket's
    refill rate regardless of how hard any other tenant bursts, because
    tenants never draw from a shared counter -- only from their own."""

    def __init__(self, total_capacity: float, total_refill_per_second: float, expected_tenants: int) -> None:
        if expected_tenants < 1:
            raise ValueError("expected_tenants must be >= 1")
        self._per_tenant_capacity = total_capacity / expected_tenants
        self._per_tenant_refill = total_refill_per_second / expected_tenants
        self._lock = threading.Lock()
        self._buckets: dict[str, TokenBucket] = {}

    def _bucket_for(self, tenant_id: str) -> TokenBucket:
        with self._lock:
            if tenant_id not in self._buckets:
                self._buckets[tenant_id] = TokenBucket(self._per_tenant_capacity, self._per_tenant_refill)
            return self._buckets[tenant_id]

    def try_consume(self, tenant_id: str, cost: float = 1.0) -> bool:
        return self._bucket_for(tenant_id).try_consume(cost)
