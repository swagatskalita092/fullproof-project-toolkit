# Leaseward -- Design

## Goal

Decide who may do what for several tenants, and be able to prove later who allowed it. No UI and no hardware.

## Parts

```
request with token
     |
gateway.py ---- identity.py     who is calling (tenant, user, role)
     |--------- ratelimiter.py  fixed share per tenant (in memory)
     |--------- authz.py        permissions and single-use leases
     |--------- auditlog.py     record in the same transaction
     |                |
     v                v
PostgreSQL        anchor file, outside the database
(tenancy.py: Row-Level Security)
```

`__main__.py` creates tables and users and checks a log. `baselines.py` holds the weak versions for the tests.

## Decisions

| Decision | Chosen | Instead of | Why |
|---|---|---|---|
| Stop use after revoke | Single-use leases | Checking again just before | A second check makes the gap smaller, a lease closes it |
| Locking | PostgreSQL row locks | A lock in Python | A Python lock protects one process and is gone after a restart |
| Tenant separation | Row-Level Security as well as filters | Filters only | One forgotten filter would leak data |
| Who is calling | Random token per user, hash stored | JWT | A token can be replaced at once, and there is no signing key to manage |
| Log protection | HMAC chain and anchor file | Plain SHA-256 chain | A plain chain can be recalculated, and a shortened one looks fine |
| One chain per tenant | Yes | One for everyone | Tenants do not wait for each other, and each log can be checked alone |
| Anchor after commit | Yes | Before | Before the commit, a failed commit would look like a deleted record |
| Anchor fails | Refuse the action | Continue | Better a closed door than an action without proof |

## Non-goals

- Single sign-on or passwords
- Several database servers
- A general library for other projects
