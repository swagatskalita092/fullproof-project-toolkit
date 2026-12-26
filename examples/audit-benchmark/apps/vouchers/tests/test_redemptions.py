def test_gift_card_pays_part_of_an_order(shop):
    code = shop.gift_card(5000)
    redemption = shop.redeem(code, 7000).json()
    assert redemption["applied_cents"] == 5000
    assert redemption["to_pay_cents"] == 2000
    assert shop.card(code)["status"] == "used_up"


def test_card_cannot_be_spent_beyond_its_balance(shop):
    code = shop.gift_card(5000)
    assert shop.redeem(code, 3000).json()["applied_cents"] == 3000
    assert shop.redeem(code, 3000).json()["applied_cents"] == 2000
    assert shop.redeem(code, 3000).status_code == 409


def test_voucher_discount_rounds_half_a_cent_up(shop):
    code = shop.voucher(percent=15, max_uses=3)
    assert shop.redeem(code, 1000).json()["applied_cents"] == 150
    assert shop.redeem(code, 1010).json()["applied_cents"] == 152
    assert shop.redeem(code, 1009).json()["applied_cents"] == 151


def test_voucher_stops_after_its_last_use(shop):
    code = shop.voucher(max_uses=2)
    assert shop.redeem(code, 1000).status_code == 201
    assert shop.redeem(code, 1000).status_code == 201
    assert shop.redeem(code, 1000).status_code == 409


def test_voucher_use_is_kept_when_the_discount_would_be_zero(shop):
    code = shop.voucher(percent=1)
    assert shop.redeem(code, 10).status_code == 409
    assert shop.card(code)["uses_left"] == 1


def test_repeated_redeem_is_charged_once(shop):
    code = shop.gift_card(5000)
    first = shop.redeem(code, 5000, key="order-1")
    again = shop.redeem(code, 5000, key="order-1")
    assert again.status_code == 201
    assert again.json() == first.json()
    assert shop.card(code)["balance_cents"] == 0


def test_key_cannot_be_reused_for_another_request(shop):
    code = shop.gift_card(5000)
    redemption = shop.redeem(code, 1000, key="order-1").json()
    assert shop.redeem(code, 2000, key="order-1").status_code == 409
    assert shop.refund(redemption["id"], key="order-1").status_code == 409
    assert shop.card(code)["balance_cents"] == 4000


def test_partial_refunds_stop_at_the_redeemed_amount(shop):
    code = shop.gift_card(5000)
    redemption_id = shop.redeem(code, 3000).json()["id"]
    assert shop.refund(redemption_id, 1000).status_code == 201
    assert shop.refund(redemption_id, 2500).status_code == 409
    assert shop.refund(redemption_id).json()["refunded_cents"] == 3000
    assert shop.refund(redemption_id).status_code == 409
    assert shop.card(code)["balance_cents"] == 5000


def test_repeated_refund_is_paid_once(shop):
    code = shop.gift_card(5000)
    redemption_id = shop.redeem(code, 3000).json()["id"]
    first = shop.refund(redemption_id, 1000, key="refund-1")
    assert shop.refund(redemption_id, 1000, key="refund-1").json() == first.json()
    assert shop.card(code)["balance_cents"] == 3000


def test_voucher_use_comes_back_after_a_full_refund(shop):
    code = shop.voucher(percent=10)
    redemption_id = shop.redeem(code, 1000).json()["id"]
    shop.refund(redemption_id, 40)
    assert shop.card(code)["uses_left"] == 0
    shop.refund(redemption_id)
    assert shop.card(code)["uses_left"] == 1
