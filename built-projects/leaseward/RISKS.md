# Leaseward -- Risks

Ranked by severity (how bad if it happens) and likelihood (how easily a simple implementation gets it wrong). Each has a test that attacks it, and a weak version that must fail the same attack.

## R1: A permission is used after it was revoked

- **Severity: Critical. Likelihood: High.** "Check, then act" is the usual pattern (CWE-367).
- **Defence:** a check returns a lease that works once, expires after 5 seconds and is cancelled by a revoke. Issuing a lease locks the permission row, so a revoke cannot slip past a lease that is not committed yet.
- **Weak version:** `BrokenAuthz` remembers the answer.
- **Test:** `test_toctou_race.py`, including two real threads and an open transaction.

## R2: One tenant reads another tenant's data

- **Severity: Critical. Likelihood: High.** One forgotten `WHERE tenant_id = ...` is enough.
- **Defence:** forced Row-Level Security on `permissions`, `leases` and `audit_log`. The app refuses to start as a role that skips it.
- **Weak version:** the same query on a table without it.
- **Test:** `test_tenant_isolation.py`.
- **Not covered:** the `users` table, because a token is looked up before the tenant is known. Only `identity.py` reads it.

## R3: The audit log is changed and nobody notices

- **Severity: High. Likelihood: Medium.**
- **Attacker:** can write to the database, but has no audit key and cannot write to the anchor file.
- **Defence:** HMAC chain, one writer per tenant at a time, an anchor outside the database after every commit, and the record saved in the same transaction as the change.
- **Weak versions:** `BrokenAuditLog` drops records silently. `UnkeyedAuditLog` is this project's own first version.
- **Test:** `test_audit_integrity.py`: edit, delete from the middle, delete the newest, rewrite everything, parallel writes, failed writes.

## R4: One tenant uses up everyone's request limit

- **Severity: Medium-High. Likelihood: High.**
- **Defence:** a fixed share per tenant. **Weak version:** one shared bucket. **Test:** `test_fair_rate_limit.py`.
- **Known limitation:** a fixed share. Unused capacity is not passed on, and each server process counts for itself.

## R5: Odd input or timing

- **Severity: Low-Medium. Likelihood: Medium.** Expired leases, double revokes, bad names. **Test:** `test_robustness.py` and `test_api_access.py`.

## R6: Someone gives themselves access, or acts as someone else

- **Severity: Critical. Likelihood: High.** Version 0.1 had this hole, and this risk was missing from this file. That is why no test looked for it.
- **Defence:** a random 256-bit token per user, stored only as a hash. Tenant, user and role come from the token. Only admins grant and revoke, only in their own tenant, and refused attempts are logged.
- **Test:** `test_api_access.py`, including the old attack and a check that every route needs a token.

## Still open

- **If both the database and the anchor file are changed, it is not noticed.** A test records this limit. A write-once service in another account would be stronger.
- **A crash between the commit and the anchor** leaves the newest record without a second copy until the next write. `verify` shows this as `unanchored`.
- **If the anchor cannot be written, the API answers 503.** No action is performed, but a grant or revoke may already be saved and logged.
- **The key cannot be changed** without losing the ability to check old records.
- **Not in the audit log:** creating users on the command line, requests without a valid token, and requests over the limit.
- **A stolen token works until it expires or is replaced** with `create-user`.
