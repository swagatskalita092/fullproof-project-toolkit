import pytest
from fastapi.testclient import TestClient

from fileshare.app import create_app
from fileshare.config import Settings

PASSWORD = "correct horse"


class Person:
    """A registered user with a logged-in client."""

    def __init__(self, client, email):
        self.client = client
        self.email = email
        response = client.post("/users", json={"email": email, "password": PASSWORD})
        assert response.status_code == 201
        self.id = response.json()["id"]
        login = client.post("/sessions", json={"email": email, "password": PASSWORD})
        self.headers = {"Authorization": f"Bearer {login.json()['token']}"}

    def request(self, method, path, **kwargs):
        return self.client.request(method, path, headers=self.headers, **kwargs)

    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self.request("POST", path, **kwargs)

    def delete(self, path):
        return self.request("DELETE", path)

    def create_team(self, name="Design"):
        return self.post("/teams", json={"name": name}).json()["id"]

    def add(self, team, person, role):
        body = {"email": person.email, "role": role}
        return self.post(f"/teams/{team}/members", json=body)

    def upload(self, team, name="plan.txt", content=b"first draft"):
        return self.post(f"/teams/{team}/files", params={"name": name}, content=content)

    def replace(self, file_id, content):
        return self.request("PUT", f"/files/{file_id}/content", content=content)

    def share(self, file_id, **options):
        return self.post(f"/files/{file_id}/links", json=options)


@pytest.fixture
def settings(tmp_path):
    return Settings(
        database_path=tmp_path / "test.db",
        storage_path=tmp_path / "blobs",
        max_upload_bytes=1000,
        team_quota_bytes=2500,
    )


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as client:
        yield client


@pytest.fixture
def owner(client):
    return Person(client, "owner@example.com")


@pytest.fixture
def colleague(client):
    return Person(client, "colleague@example.com")


@pytest.fixture
def outsider(client):
    return Person(client, "outsider@example.com")


@pytest.fixture
def team(owner):
    return owner.create_team()


@pytest.fixture
def file(owner, team):
    return owner.upload(team).json()
