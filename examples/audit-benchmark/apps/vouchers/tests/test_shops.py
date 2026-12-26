from conftest import ADMIN
from fastapi.testclient import TestClient

from app.main import app


def test_admin_routes_need_the_admin_key(client):
    body = {"name": "Book shop"}
    assert client.post("/admin/shops", json=body).status_code == 401
    wrong = {"X-Admin-Key": "wrong"}
    assert client.post("/admin/shops", json=body, headers=wrong).status_code == 401


def test_shop_routes_need_a_valid_key(client):
    assert client.get("/cards").status_code == 401
    assert client.get("/cards", headers={"X-Api-Key": "shop_x"}).status_code == 401


def test_rotated_key_replaces_the_old_one(client, shop):
    rotated = client.post(f"/admin/shops/{shop.id}/rotate-key", headers=ADMIN).json()
    assert shop.get("/cards").status_code == 401
    new = {"X-Api-Key": rotated["api_key"]}
    assert client.get("/cards", headers=new).status_code == 200


def test_deactivated_shop_is_locked_out(client, shop):
    assert shop.get("/cards").status_code == 200
    url = f"/admin/shops/{shop.id}"
    assert client.post(f"{url}/deactivate", headers=ADMIN).json()["active"] is False
    assert shop.get("/cards").status_code == 401
    assert client.post(f"{url}/rotate-key", headers=ADMIN).status_code == 409


def test_shops_cannot_reach_each_others_records(shop, other_shop):
    code = shop.gift_card()
    redemption = shop.redeem(code, 1000).json()
    assert other_shop.get(f"/cards/{code}").status_code == 404
    assert other_shop.redeem(code, 1000).status_code == 404
    assert other_shop.post(f"/cards/{code}/void").status_code == 404
    assert other_shop.get(f"/redemptions/{redemption['id']}").status_code == 404
    assert other_shop.get("/cards").json()["cards"] == []


def test_data_survives_a_restart(client, shop):
    code = shop.gift_card(5000)
    shop.redeem(code, 1500)
    with TestClient(app) as restarted:
        card = restarted.get(f"/cards/{code}", headers=shop.headers).json()
    assert card["balance_cents"] == 3500
