"""R6: nobody can give themselves access, or act as somebody else.

The first version of the API took the tenant and the user from the request
and asked for no login, so both were possible for anyone.
"""

import inspect

import pytest
from fastapi.testclient import TestClient

from leaseward import auditlog, gateway, identity, tenancy
from leaseward.ratelimiter import FairShareLimiter

DOOR = "door-1"


@pytest.fixture
def client(fresh_schema, monkeypatch):
    monkeypatch.setattr(gateway, "_limiter", FairShareLimiter(1000, 0, 10))
    with TestClient(gateway.app) as c:
        yield c


@pytest.fixture
def tokens(client):
    return {
        "admin": identity.create_user("acme", "alice", "admin"),
        "member": identity.create_user("acme", "bob"),
        "other_admin": identity.create_user("globex", "gina", "admin"),
        "other_member": identity.create_user("globex", "bob"),
    }


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def change(client, token, path, user="bob"):
    return client.post(path, json={"user_id": user, "permission": DOOR}, headers=bearer(token))


def act(client, token):
    return client.post("/act", json={"permission": DOOR}, headers=bearer(token))


def events(tenant="acme"):
    return [(r.actor, r.event, r.user_id) for r in auditlog.read_records(tenant)]


def test_every_route_needs_a_token(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths) == {"/grant", "/revoke", "/act", "/audit/verify"}
    for path, methods in paths.items():
        for method in methods:
            for headers in ({}, bearer("wrong"), {"Authorization": "Basic YTpi"}):
                assert client.request(method, path, json={}, headers=headers).status_code == 401, path


def test_an_expired_token_is_refused(client):
    token = identity.create_user("acme", "alice", "admin", valid_days=-1)
    assert change(client, token, "/grant").status_code == 401


def test_a_new_token_replaces_the_old_one(client, tokens):
    identity.create_user("acme", "bob")
    assert act(client, tokens["member"]).status_code == 401


def test_a_member_cannot_grant_or_revoke_and_the_attempt_is_logged(client, tokens):
    assert change(client, tokens["member"], "/grant").status_code == 403
    assert change(client, tokens["member"], "/revoke").status_code == 403
    assert act(client, tokens["member"]).status_code == 403
    assert events() == [("bob", "admin_denied", "bob"), ("bob", "admin_denied", "bob"), ("bob", "deny", "bob")]


def test_grant_act_revoke_act_is_fully_logged(client, tokens):
    assert change(client, tokens["admin"], "/grant").status_code == 200
    assert act(client, tokens["member"]).status_code == 200
    assert change(client, tokens["admin"], "/revoke").status_code == 200
    assert act(client, tokens["member"]).status_code == 403
    assert events() == [
        ("alice", "grant", "bob"),
        ("bob", "allow", "bob"),
        ("alice", "revoke", "bob"),
        ("bob", "deny", "bob"),
    ]
    report = client.get("/audit/verify", headers=bearer(tokens["admin"])).json()
    assert report == {"intact": True, "reason": None, "records": 4, "unanchored": 0}


def test_a_caller_cannot_act_as_someone_else(client, tokens):
    """The old attack: send another user's name. Now it is ignored."""
    change(client, tokens["admin"], "/grant")
    response = client.post(
        "/act?tenant_id=acme&user_id=bob",
        json={"permission": DOOR, "user_id": "bob", "tenant_id": "acme"},
        headers=bearer(tokens["admin"]),
    )
    assert response.status_code == 403
    assert events()[-1] == ("alice", "deny", "alice")


def test_an_admin_has_no_power_in_another_tenant(client, tokens):
    # globex has its own "bob". Granting there must not help bob at acme.
    assert change(client, tokens["other_admin"], "/grant").status_code == 200
    assert act(client, tokens["member"]).status_code == 403
    assert act(client, tokens["other_member"]).status_code == 200
    assert change(client, tokens["other_admin"], "/grant", user="alice").status_code == 404


def test_only_an_admin_can_verify_the_log(client, tokens):
    assert client.get("/audit/verify", headers=bearer(tokens["member"])).status_code == 403


@pytest.mark.parametrize("bad", ["", "a b", "x" * 101, "a\x00b", "a\n"])
def test_bad_names_are_refused(client, tokens, bad):
    assert change(client, tokens["admin"], "/grant", user=bad).status_code == 422


def test_permissions_and_log_survive_a_restart(client, tokens):
    """Nothing about access is kept in the process: every module-level object
    of the API is checked, then a new app start still knows everything."""
    change(client, tokens["admin"], "/grant")
    state = [n for n, v in vars(gateway).items() if type(v).__module__.startswith("leaseward") and not inspect.isclass(v)]
    assert state == ["_limiter"]
    tenancy.init_schema()  # what a new deployment runs; must keep the data
    with TestClient(gateway.app) as restarted:
        assert act(restarted, tokens["member"]).status_code == 200
        assert change(restarted, tokens["admin"], "/revoke").status_code == 200
        assert act(restarted, tokens["member"]).status_code == 403
    assert auditlog.verify("acme").records == 4


def test_no_action_when_the_anchor_cannot_be_written(client, tokens, monkeypatch, tmp_path):
    change(client, tokens["admin"], "/grant")
    monkeypatch.setenv("LEASEWARD_ANCHOR_PATH", str(tmp_path / "missing" / "anchors"))
    assert act(client, tokens["member"]).status_code == 503


def test_the_token_itself_is_not_stored(client, tokens):
    with tenancy.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT users::text FROM users")
        assert not any(token in row[0] for row in cur.fetchall() for token in tokens.values())
