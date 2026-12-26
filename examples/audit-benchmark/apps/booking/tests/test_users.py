def test_requests_without_a_valid_key_are_refused(client, acme):
    assert client.get("/rooms").status_code == 401
    assert client.get("/rooms", headers={"X-Api-Key": "wrong"}).status_code == 401


def test_members_cannot_use_admin_calls(client, acme):
    room = {"name": "Attic", "capacity": 4, "timezone": "Europe/Berlin"}
    assert client.get("/users", headers=acme.member).status_code == 403
    assert client.post("/rooms", json=room, headers=acme.member).status_code == 403
    assert client.delete(f"/rooms/{acme.room}", headers=acme.member).status_code == 403


def test_email_is_unique_among_active_users(client, acme):
    body = {"name": "Max Two", "email": "MAX@office.example"}
    assert client.post("/users", json=body, headers=acme.admin).status_code == 409
    client.delete(f"/users/{acme.member_id}", headers=acme.admin)
    assert client.post("/users", json=body, headers=acme.admin).status_code == 201


def test_removed_user_cannot_sign_in(client, acme):
    user_id, headers = acme.add_user("Nina")
    assert client.delete(f"/users/{user_id}", headers=acme.admin).status_code == 204
    assert client.get("/rooms", headers=headers).status_code == 401
    listed = {u["id"]: u["active"] for u in client.get("/users", headers=acme.admin).json()}
    assert listed[user_id] is False


def test_replaced_key_stops_working(client, acme):
    assert client.get("/rooms", headers=acme.member).status_code == 200
    answer = client.post(f"/users/{acme.member_id}/key", headers=acme.admin)
    assert client.get("/rooms", headers=acme.member).status_code == 401
    fresh = {"X-Api-Key": answer.json()["api_key"]}
    assert client.get("/rooms", headers=fresh).status_code == 200


def test_last_admin_stays(client, acme):
    assert client.delete(f"/users/{acme.admin_id}", headers=acme.admin).status_code == 409
    acme.add_user("Olga", role="admin")
    assert client.delete(f"/users/{acme.admin_id}", headers=acme.admin).status_code == 204
