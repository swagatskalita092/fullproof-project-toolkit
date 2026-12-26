# Leaseward

A small access-control API for several organisations (tenants) on one PostgreSQL database. An admin gives a user a permission, the user acts with it, the admin takes it away, and every step lands in an audit log that shows tampering.

What it proves, each with a weak version next to it that fails the same test:

1. **A revoked permission cannot be used, even in the split second between check and use.** A check returns a short, single-use lease that a revoke cancels.
2. **Nobody can give themselves access or act as someone else.** Tenant, user and role come from the caller's token, never from the request.
3. **Changed, missing or deleted audit records are noticed.** Records are chained with a secret key, and the newest hash is also kept outside the database.
4. **A query that forgets the tenant filter still returns only one tenant's rows.** PostgreSQL Row-Level Security enforces it on the permission, lease and audit tables.
5. **One tenant cannot use up the others' request limit.**

## The first version was wrong

An AI agent ([`fullproof-autopilot`](../../plugin/skills/fullproof-autopilot/SKILL.md)) built version 0.1. All 22 tests passed and an automatic self-audit approved it. A later review ran attacks against the API itself and found:

| Version 0.1 | Now |
|---|---|
| Anyone could grant themselves access, without a login | Admin token needed, own tenant only |
| Anyone could act under another user's name | The user comes from the token |
| Permissions and log were lost on restart, although the docs said PostgreSQL | Both are in PostgreSQL |
| Grants and revokes were not logged | Logged in the same transaction as the change |
| Deleting the newest records, or all of them, still counted as "intact" | Noticed through the anchor file |
| History could be rewritten by recalculating the hashes | Needs a key that is not in the database |
| Parallel requests broke the chain, a false tampering alarm | One writer per tenant at a time |
| Row-Level Security covered a demo table the API never used | Covers the API's own tenant tables |

The tests had checked the parts, not the API. The old audit log is kept in [`baselines.py`](leaseward/baselines.py), and the new tests attack both versions. Details: [`ENGINEERING_JOURNAL.md`](ENGINEERING_JOURNAL.md).

## What this does NOT prove

- **Not a full login system.** Tokens are created on the command line and last 30 days. No passwords, no single sign-on.
- **Tampering is detected, not prevented.** Someone who has the key, or who can change both the database and the anchor file, can hide it. Keep the anchor file where database admins cannot write.
- **The request limit is counted per process**, so two server processes allow twice as much.
- **Not a door system and not production software.** It decides who may do what. It controls no hardware.

[`RISKS.md`](RISKS.md) lists every risk with its test, and [`DESIGN.md`](DESIGN.md) explains the decisions.

## Running it

You need PostgreSQL and a normal role. Leaseward refuses superusers, because they skip Row-Level Security.

```bash
sudo -u postgres psql -c "CREATE ROLE leaseward LOGIN PASSWORD 'leaseward_test_pw'" -c "CREATE DATABASE leaseward OWNER leaseward"
pip install -r requirements.txt

export LEASEWARD_AUDIT_KEY=$(openssl rand -hex 32)     # keep it: old records cannot be checked without it
export LEASEWARD_ANCHOR_PATH=/some/other/disk/anchors.jsonl
python -m leaseward init
python -m leaseward create-user acme alice --role admin   # prints alice's token once
python -m leaseward create-user acme bob                  # prints bob's token once
uvicorn leaseward.gateway:app
```

Use `LEASEWARD_DSN` for another database. Then:

```bash
curl -X POST localhost:8000/grant -H "Authorization: Bearer $ALICE" -H "Content-Type: application/json" \
     -d '{"user_id": "bob", "permission": "door-1"}'
curl -X POST localhost:8000/act -H "Authorization: Bearer $BOB" -H "Content-Type: application/json" \
     -d '{"permission": "door-1"}'
python -m leaseward verify acme
```

Tests, 64 in total. **They delete everything in the database they run on**, so use a separate one:

```bash
python -m pytest tests/ -v
```
