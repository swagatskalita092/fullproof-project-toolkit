# Engineering Journal

> Phases 1 to 4 describe version 0.1 and are kept as they were written. Phase 5 shows what they missed.

## Phase 1 -- idea sourcing and naming

Real web search (not assumption) ruled out another RAG/chatbot/caching project: a hiring-manager write-up specifically named "production RAG pipeline with semantic caching and automated eval" as already-common advice for 2026 -- which is, bluntly, what OpsGate already is. That same search surfaced "event-driven pipeline with idempotency" and "SRE/chaos-engineering" as valued themes, but both overlap meaningfully with FlashBuy's existing duplicate-delivery/chaos-testing work. Real GitLab and Jobgether job postings for dedicated "Authorization" and "Identity and Access Management" backend roles, plus recurring RBAC/access-control language across other postings, pointed at multi-tenant authorization as a genuinely distinct, genuinely hireable gap in the existing portfolio.

The first candidate name, "TenantGuard," was checked for collisions and rejected -- a real repo (`BasuGM/Tenant-Guard`) already exists with nearly identical scope (RBAC, Postgres RLS, rate limiting). "Bulkhead" and "Gatewarden" were also checked and rejected for the same reason. "Leaseward" came back clear and also names the actual mechanism (access leases) rather than being a generic security buzzword.

## Phase 2 -- build, adversarial testing, and what was (and wasn't) found

Built incrementally: `authz.py` (leases) first, then `tenancy.py` + real Postgres RLS, then `auditlog.py`, then `ratelimiter.py`, with each component's deliberately-broken baseline written alongside its real implementation from the start, not bolted on after.

**Honest result: all 22 tests passed on the first full run.** No implementation bug was found and fixed this time -- unlike the methodology's ideal case, there's no dramatic root-cause story to tell here. What the first run did validate is that each broken baseline genuinely demonstrates its failure mode before the real implementation is even in the comparison:

- `BrokenAuthz` really does let a revoked permission's action through, both in a deterministic sequenced test and in a genuine two-thread concurrency test with an injected race window.
- The unprotected comparison table really does leak both tenants' rows to a single "forgot the WHERE clause" query; the RLS-protected table, given the exact same buggy query code, does not.
- `BrokenAuditLog` really does silently drop a record under a simulated write failure, with no field in its own stored data capable of revealing the gap; the real `AuditLog` either recovers via retry or raises loudly, and a record spliced out of its hash chain after the fact is independently detectable.
- `BrokenLimiter`'s single global bucket really does let a bursting tenant consume nearly the entire shared pool, leaving almost nothing for three quiet tenants sending normal traffic; `FairShareLimiter`, given the identical burst scenario, holds every tenant to exactly their guaranteed floor.

One real design correction happened during the build, not from a failing test but from re-reading the RLS policy before writing it: an easy mistake with Postgres RLS is enabling it (`ENABLE ROW LEVEL SECURITY`) without also forcing it (`FORCE ROW LEVEL SECURITY`) -- without `FORCE`, the table owner is exempt from the policy by default, and the application in this design connects as the table's own owner. Missing `FORCE` here would have silently defeated the entire invariant 2 story for this specific setup. This is called out explicitly in `rls_policies.sql` so it isn't a trap for a reader who copies the pattern without the comment.

## Phase 3 -- independent verification

Run a second way, in a second environment, before trusting the Phase 2 result:

| Environment | Python | Postgres | Result |
|---|---|---|---|
| Cloud build sandbox | 3.13.18, Linux | Real installed `postgresql` 16 server (apt package, Unix socket on localhost:5432) | 22 passed |
| Device bridge sandbox (separate machine) | 3.10.12, Linux | Embedded `pgserver` (bundled Postgres binary, no root, its own Unix socket path) | 22 passed |

Two different Postgres code paths, not just two different Python interpreters -- a real system-installed server vs. an embedded one started with no root access -- which matters specifically for the RLS tests, since RLS behavior is a property of the Postgres server itself.

## Phase 4 -- independent self-audit

A fresh subagent, briefed only with RISKS.md/DESIGN.md/the code, audited the project with no involvement in building it. Its findings, reported honestly rather than rounded up:

- **R1-R3 and R5: confirmed solid.** It independently reran the TOCTOU concurrency test 20x to check for flakiness (none found), independently reproduced the broken-vs-real outcome for authz outside pytest, and -- notably -- independently re-verified the `FORCE ROW LEVEL SECURITY` claim from Phase 2 by building a parallel table with RLS enabled but *not* forced, and confirmed it really does leak both tenants' rows to the table owner. That near-miss was real, not a decorative caveat.
- **R4: a real naming gap, not a fake test.** The audit found that `FairShareLimiter`'s discrimination against `BrokenLimiter` is genuine (confirmed via the test's own before/after numbers), but the mechanism is a *static* per-tenant partition (total capacity divided by a fixed `expected_tenants` count), not a dynamic/elastic fair-share scheme that reclaims an idle tenant's unused quota for others. The name slightly overclaims what the implementation does. Recorded as a known limitation in RISKS.md rather than silently fixed or silently ignored -- a static floor-guarantee is still a real, correctly-proven invariant, just a narrower one than "fair-share" alone might suggest.
- **One real process gap the audit caught:** this journal's Phase 3 section was written as an unfilled placeholder before the second-environment run actually happened, and was left that way when the run finished -- a real example of documentation outrunning what the artifacts showed, exactly the class of problem `methodology-consistency-check` and this phase exist to catch. Fixed by writing up the actual run above, with real numbers, instead of a promise to fill it in later.

## Phase 5 -- the approved version could be broken (24 December 2026)

Version 0.1 had 22 passing tests and a clean self-audit. A later review, done with AI help, sent requests to the API instead of reading the tests:

- `POST /grant` without any login gave the caller access.
- `POST /act` with another user's name worked.
- Deleting the last two audit records, or all of them, still returned "intact".
- Changing an old "deny" to "grant" and recalculating the hashes returned "intact".
- In a stress test, 8 threads writing at once broke the chain in 30 of 30 runs, although nobody had tampered with it.
- `RISKS.md` and the README said permissions, leases and log were in PostgreSQL. They were Python objects, lost on restart. Row-Level Security protected a demo table that the API never touched.

**Root cause.** The tests were written from `RISKS.md`, and `RISKS.md` had no entry for "who is calling?". The self-audit was given the same file, so it checked that the listed risks were tested, not whether the list was complete. The tests also called the classes directly, and none of them sent a request to the API.

**Fix.** Tokens and roles, permissions and log in PostgreSQL, a keyed chain with an anchor outside the database, and records saved together with the change. Moving to PostgreSQL opened a new race that the old in-memory lock did not have: a revoke cannot see a lease that is not committed yet. A row lock closes it, with its own test.

**How it was checked.**

- 64 tests pass, including the old attacks sent to the API.
- 12 protections were removed one at a time (for example the admin check, the row lock, the secret key). Each time at least one test failed.
- On a real server with two processes, access and log survived a restart. 40 more requests sent 20 at a time left the log intact, and deleting the newest records was then reported.

What is still open is listed at the end of `RISKS.md`.
