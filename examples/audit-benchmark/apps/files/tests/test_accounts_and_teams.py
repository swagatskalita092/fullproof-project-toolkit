from conftest import PASSWORD


def test_email_can_be_registered_once_ignoring_case(client, owner):
    body = {"email": "Owner@Example.com", "password": PASSWORD}
    assert client.post("/users", json=body).status_code == 409


def test_invalid_registration_does_not_echo_the_password(client):
    response = client.post("/users", json={"email": "nobody", "password": "short"})
    assert response.status_code == 422
    assert "short" not in response.text.replace("shorter", "")


def test_login_with_wrong_password_is_refused(client, owner):
    body = {"email": owner.email, "password": "something else"}
    assert client.post("/sessions", json=body).status_code == 401


def test_requests_without_valid_token_are_refused(client, team):
    assert client.get("/teams").status_code == 401
    headers = {"Authorization": "Bearer made-up"}
    assert client.get(f"/teams/{team}/files", headers=headers).status_code == 401


def test_logout_ends_the_session(owner):
    assert owner.delete("/sessions/current").status_code == 204
    assert owner.get("/teams").status_code == 401


def test_members_see_their_teams_and_roles(owner, colleague, team):
    assert owner.add(team, colleague, "viewer").status_code == 201
    expected = [{"id": team, "name": "Design", "role": "viewer"}]
    assert colleague.get("/teams").json()["teams"] == expected
    members = colleague.get(f"/teams/{team}/members").json()["members"]
    assert [(m["email"], m["role"]) for m in members] == [
        ("colleague@example.com", "viewer"),
        ("owner@example.com", "owner"),
    ]


def test_only_owners_manage_members(owner, colleague, outsider, team):
    owner.add(team, colleague, "editor")
    assert colleague.add(team, outsider, "viewer").status_code == 403
    assert colleague.delete(f"/teams/{team}/members/{owner.id}").status_code == 403


def test_removed_member_loses_access_at_once(owner, colleague, team, file):
    owner.add(team, colleague, "editor")
    assert colleague.get(f"/files/{file['id']}/content").status_code == 200
    assert owner.delete(f"/teams/{team}/members/{colleague.id}").status_code == 204
    assert colleague.get(f"/files/{file['id']}/content").status_code == 404


def test_last_owner_cannot_leave(owner, colleague, team):
    assert owner.delete(f"/teams/{team}/members/{owner.id}").status_code == 409
    owner.add(team, colleague, "owner")
    assert owner.delete(f"/teams/{team}/members/{owner.id}").status_code == 204
