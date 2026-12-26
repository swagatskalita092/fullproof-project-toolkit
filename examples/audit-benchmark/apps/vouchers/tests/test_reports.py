from datetime import datetime, timedelta, timezone

from app import clock


def test_summary_includes_the_first_and_the_last_day(shop, monkeypatch):
    start = datetime(2026, 3, 1, tzinfo=timezone.utc)
    end = datetime(2026, 3, 31, 23, 59, 59, tzinfo=timezone.utc)
    second = timedelta(seconds=1)
    for moment in (start - second, start, end, end + second):
        monkeypatch.setattr(clock, "now", lambda moment=moment: moment)
        redemption = shop.redeem(shop.gift_card(1000), 400).json()
        shop.refund(redemption["id"], 100)
    report = shop.get("/reports/summary", **{"from": "2026-03-01", "to": "2026-03-31"})
    assert report.json() == {
        "gift_cards_issued": {"count": 2, "cents": 2000},
        "redeemed": {"count": 2, "cents": 800, "refunded_cents": 200},
    }


def test_summary_refuses_a_reversed_range(shop):
    params = {"from": "2026-03-31", "to": "2026-03-01"}
    assert shop.get("/reports/summary", **params).status_code == 422


def test_outstanding_counts_only_spendable_money(shop, other_shop, monkeypatch):
    shop.redeem(shop.gift_card(5000), 2000)
    shop.redeem(shop.gift_card(1000), 1000)
    shop.post(f"/cards/{shop.gift_card(700)}/void")
    shop.gift_card(800, expires_at=(clock.now() + timedelta(days=1)).isoformat())
    other_shop.gift_card(9000)
    later = clock.now() + timedelta(days=2)
    monkeypatch.setattr(clock, "now", lambda: later)
    assert shop.get("/reports/outstanding").json() == {"cards": 1, "cents": 3000}
