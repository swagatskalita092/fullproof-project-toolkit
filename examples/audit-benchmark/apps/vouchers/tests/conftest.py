import pytest
from fastapi.testclient import TestClient

from app.main import app

ADMIN = {"X-Admin-Key": "test-admin"}


class Shop:
    """A shop's view of the API: a client that sends the shop's key."""

    def __init__(self, client, name):
        created = client.post("/admin/shops", json={"name": name}, headers=ADMIN).json()
        self.id = created["id"]
        self.client = client
        self.headers = {"X-Api-Key": created["api_key"]}

    def get(self, url, **params):
        return self.client.get(url, params=params, headers=self.headers)

    def post(self, url, json=None, key=None):
        headers = dict(self.headers)
        if key is not None:
            headers["Idempotency-Key"] = key
        return self.client.post(url, json=json, headers=headers)

    def gift_card(self, cents=5000, **extra):
        response = self.post("/gift-cards", {"amount_cents": cents, **extra})
        assert response.status_code == 201, response.text
        return response.json()["cards"][0]["code"]

    def voucher(self, percent=10, **extra):
        response = self.post("/vouchers", {"percent": percent, **extra})
        assert response.status_code == 201, response.text
        return response.json()["code"]

    def redeem(self, code, total, order="A-1", key=None):
        body = {"order_ref": order, "order_total_cents": total}
        return self.post(f"/cards/{code}/redeem", body, key)

    def refund(self, redemption_id, cents=None, key=None):
        body = {} if cents is None else {"amount_cents": cents}
        return self.post(f"/redemptions/{redemption_id}/refund", body, key)

    def card(self, code):
        return self.get(f"/cards/{code}").json()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("VOUCHERS_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("VOUCHERS_ADMIN_KEY", ADMIN["X-Admin-Key"])
    with TestClient(app) as client:
        yield client


@pytest.fixture
def shop(client):
    return Shop(client, "Book shop")


@pytest.fixture
def other_shop(client):
    return Shop(client, "Tea shop")
