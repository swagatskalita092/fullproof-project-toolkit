# Leaseward

A multi-tenant backend authorization and rate-limiting layer that proves four invariants adversarially, not by assertion:

1. **A permission check can never race its own revocation.** Short-lived, single-use access leases close the TOCTOU window a naive "check a boolean, then act" pattern leaves open.
2. **Cross-tenant data leakage is impossible even from a handler that forgot its own tenant filter.** Enforced a second time at the database layer via Postgres Row-Level Security, independent of whatever the application code does.
3. **The authorization audit log can never silently drop an entry.** Hash-chained records, independently re-verified -- never trusting the logger's own "it worked" return value.
4. **No single tenant can starve others sharing a rate-limited resource pool.** Per-tenant fair-share buckets, verified under real adversarial burst traffic.

Built with the same methodology as [GroundedAsk](https://github.com/swagatskalita092/grounded-ask) and [OpsGate](../opsgate/): for every invariant, a deliberately-broken baseline sits next to the real implementation, and the test suite has to prove it can tell them apart -- not just that the real one "works."

See [`DESIGN.md`](DESIGN.md) for the architecture and decisions, [`RISKS.md`](RISKS.md) for the full severity x likelihood breakdown of each invariant and its adversarial test, and [`ENGINEERING_JOURNAL.md`](ENGINEERING_JOURNAL.md) for how it was actually built and verified, including what wasn't found.

## Why this exists

A multi-tenant SaaS backend that "has RBAC" and "has rate limiting" isn't the same as one where those claims have actually been adversarially tested. Authorization and tenant-isolation bugs are a real, recurring class of production incident, not a hypothetical -- and GitLab runs whole backend engineering teams under the title "Authorization" for exactly this reason. This project is the same discipline [the Fullproof Project Toolkit](../../) applies everywhere else, aimed at that specific, real, hireable problem.

## What this does NOT prove

- **Not a full identity provider.** Users/tenants are a local stub model, no OAuth/OIDC.
- **Not horizontally distributed.** Single-node Postgres; a distributed deployment's lease-store consistency across nodes is a different, larger problem not addressed here.
- **Not tamper-proof against a malicious operator with database access.** The audit log detects accidental or bug-induced gaps via its hash chain; it does not defend against someone with direct DB access deleting the whole table. A production system wanting that guarantee would mirror the log to external, write-once storage.
- **Not a general-purpose RBAC library.** This is a portfolio-grade proof of four specific invariants, not something meant for drop-in production reuse.

## Running it

Requires a local Postgres instance (see `leaseward/tenancy.py` for the connection string / `LEASEWARD_DSN` env var).

```bash
pip install -r requirements.txt
python -c "from leaseward import tenancy; tenancy.reset_schema()"
python -m pytest tests/ -v
```

22 tests, covering all four invariants plus a fifth robustness pass (expired leases, double revokes, edge-case input).

To run the demo API:

```bash
uvicorn leaseward.gateway:app --reload
```
