# Leaseward -- Risks

Each invariant below is ranked by severity (how bad if false) x likelihood (how easily it actually breaks in a naive implementation), with the adversarial test designed to catch exactly that failure, plus the deliberately-broken baseline that proves the test actually bites.

## R1: Permission check races its own revocation (TOCTOU)

- **Severity: Critical.** A user acts with a permission that was revoked a moment earlier -- a real privilege-escalation class bug (CWE-367), not a cosmetic one.
- **Likelihood: High in naive implementations.** "Check the boolean, then act" is the default pattern most people reach for; the race window is small but real, and gets wider under load (exactly when it matters most).
- **Adversarial test:** `test_toctou_race.py` -- a test harness that deliberately interleaves a revoke with an in-flight permission use (via a controllable injection hook, not relying on uncontrolled thread-scheduling luck, so the race is forced and deterministic rather than flaky).
- **Broken baseline:** `BrokenAuthz` -- checks a boolean permission flag, then acts, with no lease. The forced-interleaving test must demonstrate it lets the revoked action through at least once.
- **Real implementation:** `AccessLease` -- a single-use, short-TTL lease issued at check time and consumed atomically at use time; a revoke invalidates any outstanding lease. The same forced interleaving must never let a revoked lease be used.

## R2: Cross-tenant data leak from a single buggy handler

- **Severity: Critical.** One missed `WHERE tenant_id = ?` and tenant A reads tenant B's rows -- a real, recurring class of SaaS data-breach.
- **Likelihood: High.** App-layer filtering bugs are common precisely because they're easy to miss in a new endpoint; this is why real systems use defense-in-depth rather than trusting one layer.
- **Adversarial test:** `test_tenant_isolation.py` -- a handler written *deliberately* without a tenant filter, run against the real Postgres instance with RLS policies active.
- **Broken baseline:** the same buggy handler run against a database *without* RLS policies applied -- must demonstrably leak cross-tenant rows, proving the test can actually detect a leak.
- **Real implementation:** RLS policies enforced at the database layer, independent of the handler. The buggy handler, run against the RLS-protected database, must return zero cross-tenant rows -- verified by a query issued directly as a second tenant's session, not by trusting the handler's own result set.

## R3: Audit log silently drops a grant/deny decision

- **Severity: High.** An authorization audit trail that can silently lose entries is useless for incident response or compliance -- the absence of evidence looks identical to "nothing happened."
- **Likelihood: Medium.** A naive logger that swallows a write failure (disk full, connection drop) rather than surfacing or retrying it will drop entries exactly when something is already going wrong.
- **Adversarial test:** `test_audit_integrity.py` -- simulate a write failure mid-stream and check whether the gap is detectable from the stored log alone.
- **Broken baseline:** `BrokenAuditLog` -- appends records with no chaining and no failure handling; under a simulated write failure, the gap is undetectable by inspecting the log itself.
- **Real implementation:** hash-chained `AuditLog` (each record's hash includes the previous record's hash) plus `recompute_audit_integrity()`, an independent function that walks the stored chain and flags any break -- never trusting the writer's own success/failure return value.

## R4: One tenant starves others on a shared rate-limited resource

- **Severity: Medium-High.** Not a security breach, but a real availability/fairness failure -- one noisy or abusive tenant degrading service for every other tenant sharing the pool.
- **Likelihood: High in naive implementations.** A single global token bucket is the simplest thing to build and the easiest to starve.
- **Adversarial test:** `test_fair_rate_limit.py` -- simulate one tenant bursting far beyond their fair share while other tenants send steady normal-rate traffic; measure each tenant's actual throughput.
- **Broken baseline:** `BrokenLimiter` -- a single global bucket shared by all tenants. Under the burst scenario, other tenants' measured throughput must drop well below their fair share.
- **Real implementation:** `FairShareLimiter` -- per-tenant buckets drawing from a shared pool with a per-tenant floor. Under the same burst scenario, every other tenant's throughput must stay at or above their guaranteed floor.
- **Known limitation (caught by independent self-audit):** this is a *static* per-tenant partition -- the pool is divided evenly by a fixed `expected_tenants` count, not a dynamic/elastic scheme that reclaims an idle tenant's unused quota for others. The invariant actually proven is "no tenant can be pushed below their guaranteed floor," which is real and adversarially tested -- but a reader expecting adaptive, Linux-CFS-style fairness that lets a quiet tenant's spare capacity flow to a busy one would be reaching for something this version doesn't do.

## R5 (lower priority, robustness): malformed/edge-case input

- **Severity: Low-Medium.** Not a core invariant, but a real crash or hang on malformed input (an expired lease reused, a revoke issued twice, an empty tenant context) would undercut trust in the rest of the system.
- **Likelihood: Medium.** Edge cases like double-revoke and expired-lease reuse are easy to leave unhandled.
- **Test:** `test_robustness.py` -- expired-lease reuse attempt, double-revoke idempotency, malformed/empty requests. No crash, and no incorrect grant.

## Explicitly deferred (not in v1, stated honestly)

- **No horizontal scaling / distributed consensus** -- the lease store and audit log are single-node Postgres. A distributed version would need to address lease-store consistency across nodes, which is a different, larger problem not covered here.
- **No real identity provider integration** -- tenant/user identity is a local stub, not OAuth/OIDC. The invariants proven here are about authorization logic, not authentication.
- **Audit log is append-only locally, not externally mirrored** -- a fully tamper-proof log in an adversarial-operator threat model would need write-once external storage (e.g. a separate write-only sink); this version detects accidental/bug-induced gaps, not a malicious operator deleting the whole log file.
