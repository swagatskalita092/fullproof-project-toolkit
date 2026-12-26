"""Using cards on orders and refunding those uses."""

import sqlite3

from app import cards, clock, codes, idempotency
from app.db import write_transaction
from app.errors import Conflict, NotFound


def _percent_of(total_cents: int, percent: int) -> int:
    """Share of the total in whole cents, half a cent rounded up."""
    return (total_cents * percent + 50) // 100


def redeem(
    conn: sqlite3.Connection, shop_id: int, code: str, order_ref: str,
    order_total_cents: int, idempotency_key: str | None,
) -> dict:
    """Apply a card to an order and return how much the customer still pays."""
    request = {
        "operation": "redeem",
        "code": codes.normalise(code),
        "order_ref": order_ref,
        "order_total_cents": order_total_cents,
    }
    card = cards.find(conn, shop_id, code)
    with write_transaction(conn):
        answer = idempotency.find_answer(conn, shop_id, idempotency_key, request)
        if answer is not None:
            return answer

        status = cards.status_of(card)
        if status != "active":
            raise Conflict(f"card is {status}")

        if card["kind"] == "gift_card":
            applied = min(card["balance_cents"], order_total_cents)
            conn.execute(
                "UPDATE cards SET balance_cents = ? WHERE id = ?",
                (card["balance_cents"] - applied, card["id"]),
            )
        else:
            applied = _percent_of(order_total_cents, card["percent"])
            if applied == 0:
                raise Conflict("order total is too small for this voucher")
            conn.execute(
                "UPDATE cards SET uses_left = ? WHERE id = ?",
                (card["uses_left"] - 1, card["id"]),
            )

        cursor = conn.execute(
            """
            INSERT INTO redemptions
                (card_id, order_ref, order_total_cents, applied_cents, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (card["id"], order_ref, order_total_cents, applied, clock.now_text()),
        )
        answer = get(conn, shop_id, cursor.lastrowid)
        idempotency.save_answer(conn, shop_id, idempotency_key, request, answer)
    return answer


def _to_public(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "code": codes.display(row["code"]),
        "order_ref": row["order_ref"],
        "order_total_cents": row["order_total_cents"],
        "applied_cents": row["applied_cents"],
        "to_pay_cents": row["order_total_cents"] - row["applied_cents"],
        "refunded_cents": row["refunded_cents"],
        "created_at": row["created_at"],
    }


def get(conn: sqlite3.Connection, shop_id: int, redemption_id: int) -> dict:
    row = conn.execute(
        """
        SELECT r.*, c.code FROM redemptions r JOIN cards c ON c.id = r.card_id
         WHERE r.id = ? AND c.shop_id = ?
        """,
        (redemption_id, shop_id),
    ).fetchone()
    if row is None:
        raise NotFound("redemption not found")
    return _to_public(row)


def refund(
    conn: sqlite3.Connection, shop_id: int, redemption_id: int,
    amount_cents: int | None, idempotency_key: str | None,
) -> dict:
    """Give back part of a redemption, or all that is left if no amount is given."""
    request = {
        "operation": "refund",
        "redemption_id": redemption_id,
        "amount_cents": amount_cents,
    }
    with write_transaction(conn):
        answer = idempotency.find_answer(conn, shop_id, idempotency_key, request)
        if answer is not None:
            return answer

        row = conn.execute(
            """
            SELECT r.*, c.kind, c.voided_at
              FROM redemptions r JOIN cards c ON c.id = r.card_id WHERE r.id = ?
            """,
            (redemption_id,),
        ).fetchone()
        if row is None:
            raise NotFound("redemption not found")
        if row["voided_at"] is not None:
            raise Conflict("card is voided")

        refundable = row["applied_cents"] - row["refunded_cents"]
        amount = refundable if amount_cents is None else amount_cents
        if refundable == 0:
            raise Conflict("redemption is already fully refunded")
        if amount > refundable:
            raise Conflict(f"only {refundable} cents can still be refunded")

        conn.execute(
            "UPDATE redemptions SET refunded_cents = refunded_cents + ? WHERE id = ?",
            (amount, redemption_id),
        )
        if row["kind"] == "gift_card":
            conn.execute(
                "UPDATE cards SET balance_cents = balance_cents + ? WHERE id = ?",
                (amount, row["card_id"]),
            )
        elif amount == refundable:
            conn.execute(
                "UPDATE cards SET uses_left = uses_left + 1 WHERE id = ?", (row["card_id"],)
            )
        answer = {
            "redemption_id": redemption_id,
            "amount_cents": amount,
            "refunded_cents": row["refunded_cents"] + amount,
        }
        idempotency.save_answer(conn, shop_id, idempotency_key, request, answer)
    return answer
