from datetime import timedelta

import pytest

from app import clock


def test_gift_card_starts_with_its_full_balance(shop):
    card = shop.card(shop.gift_card(5000))
    assert card["status"] == "active"
    assert card["initial_cents"] == card["balance_cents"] == 5000


def test_batch_issues_distinct_codes(shop):
    cards = shop.post("/gift-cards", {"amount_cents": 1000, "count": 200}).json()["cards"]
    assert len({card["code"] for card in cards}) == 200


def test_code_can_be_typed_in_any_case_and_without_dashes(shop):
    code = shop.gift_card()
    assert shop.card(code.lower().replace("-", ""))["code"] == code
    assert shop.card(code.replace("-", " "))["code"] == code


@pytest.mark.parametrize(
    "body",
    [
        {"amount_cents": 0},
        {"amount_cents": 10.5},
        {"amount_cents": 1000, "count": 501},
        {"amount_cents": 1000, "expires_at": "2020-01-01T00:00:00Z"},
        {"amount_cents": 1000, "expires_at": "2090-01-01T00:00:00"},
    ],
)
def test_bad_gift_card_requests_are_refused(shop, body):
    assert shop.post("/gift-cards", body).status_code == 422


def test_card_stops_working_when_it_expires(shop, monkeypatch):
    expiry = clock.now() + timedelta(days=30)
    code = shop.gift_card(expires_at=expiry.isoformat())
    monkeypatch.setattr(clock, "now", lambda: expiry - timedelta(seconds=1))
    assert shop.redeem(code, 1000).status_code == 201
    monkeypatch.setattr(clock, "now", lambda: expiry)
    assert shop.card(code)["status"] == "expired"
    assert shop.redeem(code, 1000).status_code == 409


def test_voided_card_cannot_be_used(shop):
    code = shop.gift_card()
    redemption = shop.redeem(code, 1000).json()
    assert shop.post(f"/cards/{code}/void").json()["status"] == "voided"
    assert shop.post(f"/cards/{code}/void").status_code == 200
    assert shop.redeem(code, 1000).status_code == 409
    assert shop.refund(redemption["id"]).status_code == 409


def test_list_can_be_walked_page_by_page(shop):
    issued = [shop.gift_card() for _ in range(5)]
    seen, params = [], {"limit": 2}
    while True:
        page = shop.get("/cards", **params).json()
        seen += [card["code"] for card in page["cards"]]
        if page["next_cursor"] is None:
            break
        params["cursor"] = page["next_cursor"]
    assert seen == issued[::-1]
