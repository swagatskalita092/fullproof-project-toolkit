from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


class Company:
    """A signed-up company with an admin, a member and one room."""

    def __init__(self, client, name):
        self.client = client
        answer = client.post(
            "/companies",
            json={"name": name, "admin_name": "Ada", "admin_email": f"ada@{name.lower()}.example"},
        )
        assert answer.status_code == 201
        self.admin_id = answer.json()["admin"]["id"]
        self.admin = {"X-Api-Key": answer.json()["admin"]["api_key"]}
        self.member_id, self.member = self.add_user("Max")
        self.room = self.add_room("Lotus", capacity=8)

    def add_user(self, name, role="member"):
        body = {"name": name, "email": f"{name.lower()}@office.example", "role": role}
        answer = self.client.post("/users", json=body, headers=self.admin)
        assert answer.status_code == 201
        return answer.json()["id"], {"X-Api-Key": answer.json()["api_key"]}

    def add_room(self, name, capacity=8, timezone="Asia/Kolkata"):
        body = {"name": name, "capacity": capacity, "timezone": timezone}
        answer = self.client.post("/rooms", json=body, headers=self.admin)
        assert answer.status_code == 201
        return answer.json()["id"]

    def book(self, start, minutes=60, headers=None, path="/bookings", **fields):
        body = {
            "room_id": self.room,
            "title": "Planning",
            "start": start.isoformat(),
            "end": (start + timedelta(minutes=minutes)).isoformat(),
            **fields,
        }
        return self.client.post(path, json=body, headers=headers or self.member)


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(str(tmp_path / "test.db"))) as client:
        yield client


@pytest.fixture
def acme(client):
    return Company(client, "Acme")


@pytest.fixture
def globex(client):
    return Company(client, "Globex")


@pytest.fixture
def at():
    """Builds a UTC time some days from now: at(3, 9, 30) is 09:30 in three days."""
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return lambda days, hour=9, minute=0: today + timedelta(days=days, hours=hour, minutes=minute)
