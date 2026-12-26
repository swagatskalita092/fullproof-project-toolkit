from datetime import datetime, timedelta, timezone

from fileshare import links


def test_link_works_without_an_account(client, owner, file):
    link = owner.share(file["id"]).json()
    response = client.get(link["path"])
    assert response.status_code == 200
    assert response.content == b"first draft"


def test_link_serves_the_current_version(client, owner, file):
    link = owner.share(file["id"]).json()
    owner.replace(file["id"], b"second draft")
    assert client.get(link["path"]).content == b"second draft"


def test_link_password(client, owner, file):
    link = owner.share(file["id"], password="s3cret").json()
    assert client.get(link["path"]).status_code == 401
    wrong = client.get(link["path"], headers={"X-Link-Password": "guess"})
    assert wrong.status_code == 403
    right = client.get(link["path"], headers={"X-Link-Password": "s3cret"})
    assert right.content == b"first draft"
    assert owner.get(f"/files/{file['id']}/links").json()["links"][0]["downloads"] == 1


def test_link_expires(client, owner, file, monkeypatch):
    now = datetime.now(timezone.utc)
    link = owner.share(file["id"], expires_at=(now + timedelta(hours=1)).isoformat()).json()
    assert client.get(link["path"]).status_code == 200
    monkeypatch.setattr(links, "utc_now", lambda: now + timedelta(hours=1, seconds=1))
    assert client.get(link["path"]).status_code == 410


def test_expiry_in_the_past_is_refused(owner, file):
    assert owner.share(file["id"], expires_at="2020-01-01T00:00:00Z").status_code == 422


def test_link_stops_at_its_download_limit(client, owner, file):
    link = owner.share(file["id"], max_downloads=2).json()
    statuses = [client.get(link["path"]).status_code for _ in range(3)]
    assert statuses == [200, 200, 410]


def test_revoked_link_stops_working(client, owner, file):
    link = owner.share(file["id"]).json()
    assert owner.delete(f"/files/{file['id']}/links/{link['id']}").status_code == 204
    assert client.get(link["path"]).status_code == 404


def test_links_end_with_their_file(client, owner, file):
    link = owner.share(file["id"]).json()
    owner.delete(f"/files/{file['id']}")
    assert client.get(link["path"]).status_code == 404
