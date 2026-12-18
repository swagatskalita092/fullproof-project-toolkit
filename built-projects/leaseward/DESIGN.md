# Leaseward -- Design

## What this is

A multi-tenant backend authorization layer that proves four real invariants about a class of bug that actually ships in production systems: permission checks racing their own revocation, tenant data leaking across a single buggy handler, authorization decisions silently vanishing from the audit trail, and one noisy tenant starving everyone else sharing a resource pool.

This is deliberately not an AI/LLM project (GroundedAsk and OpsGate already cover that territory) -- it's squarely backend/full-stack, matching the target roles this run was scoped for, and the invariant set is grounded in real signal: GitLab runs dedicated "Authorization" backend engineering teams, RBAC/access-control requirements recur across real job postings, and multi-tenant isolation bugs are a standing, well-documented class of real-world incident (not a hypothetical).

## The four invariants (what this proves)

1. **A permission check can never race its own revocation (TOCTOU-safe authorization).** A naive "check a boolean, then act" pattern has a window between the check and the use where a concurrent revoke can land and be ignored. Leaseward issues short-lived, single-use **access leases** instead of boolean answers -- a lease is consumed atomically at use time, and a lease outstanding at revoke time is invalidated, not just the underlying permission flag.
2. **Cross-tenant data leakage is impossible even when application code has a bug.** Tenant filtering is enforced twice: once in application queries (which can have bugs), and independently at the database layer via Postgres Row-Level Security policies keyed to the connection's tenant context. The adversarial test is a handler that *deliberately forgets* its tenant filter -- RLS must still return zero cross-tenant rows.
3. **An authorization audit log can never silently drop an entry.** Every grant/deny decision is written as a hash-chained, append-only record. Integrity is checked by an independent recomputation of the chain from the stored records themselves -- never by trusting the logger's own "write succeeded" return value, the same "never trust the engine's own self-report" principle GroundedAsk and OpsGate both apply, applied here to audit logging instead of grounding/eval.
4. **No single tenant can starve others sharing a rate-limited resource pool.** A fair-share limiter guarantees each tenant a minimum throughput floor regardless of how hard one tenant bursts, verified under real adversarial burst-traffic simulation, not just "does the limiter reject requests over N/sec."

## Non-goals

- Not a full identity provider / SSO system. Users and tenants are a stub local model; no OAuth/OIDC flow is implemented.
- Not horizontally distributed. Single-node Postgres, not a distributed-consensus or multi-region system -- the invariants are about correctness under concurrency and adversarial input, not distributed-systems failure modes.
- No UI. This is an API-level proof, demonstrated via a CLI and a test suite, the same shape as GroundedAsk and OpsGate.
- Not a general-purpose RBAC library meant for production reuse -- it's a portfolio-grade proof of four specific invariants, documented honestly as such.

## Architecture

```
Client / CLI
     |
     v
FastAPI app (gateway.py)
     |-- authz.py       -- AccessLease issuance + consumption (real) / BrokenAuthz (naive boolean recheck, for adversarial proof)
     |-- ratelimiter.py -- FairShareLimiter (real) / BrokenLimiter (global bucket, for adversarial proof)
     |-- auditlog.py    -- hash-chained AuditLog (real) / BrokenAuditLog (silently drops under simulated failure, for adversarial proof)
     |
     v
Postgres (tenancy.py sets session tenant context; rls_policies.sql enforces isolation independently of app code)
```

## Decisions

| Decision | Chosen | Alternative considered | Why |
|---|---|---|---|
| TOCTOU defense mechanism | Short-lived, single-use access leases | Re-checking the permission boolean right before the action | A recheck only narrows the race window, it doesn't close it; a lease makes "check" and "use" the same atomic operation |
| Tenant isolation enforcement | Postgres Row-Level Security, independent of app-layer filtering | Rely solely on application-layer `WHERE tenant_id = ?` filtering | App-layer filtering is one missed `WHERE` clause away from a leak; RLS is enforced by the database regardless of what the handler code does |
| Audit integrity check | Hash-chained records + independent chain recomputation | Trust the audit writer's return value / a simple row count | A writer that silently drops a row would report success either way; hash-chaining makes a gap detectable from the data itself |
| Rate limiter fairness | Per-tenant token buckets drawing from a shared pool with a max-share cap | A single global token bucket shared by all tenants | A global bucket lets one bursting tenant consume the entire pool; per-tenant allocation with a floor guarantees fairness |
| Language/stack | Python, FastAPI, Postgres | Node/Express | Postgres RLS is the load-bearing mechanism for invariant 2; Python keeps the rest of the stack consistent with GroundedAsk and OpsGate |
| Where this lives | `built-projects/leaseward/` in the Fullproof Project Toolkit repo | A new standalone repo | Matches this toolkit's established pattern (see OpsGate) -- one repo, not scattered ones |

## Scope note

This is the "deeper, multi-session" scope chosen for this run -- four invariants, each with a real adversarial test and a deliberately-broken baseline, is a meaningfully larger build than OpsGate's three-plus-one. Built and verified in phases across this session.
