"""Figures for a shop's bookkeeping."""

import sqlite3
from datetime import date

from app import clock


def summary(conn: sqlite3.Connection, shop_id: int, first: date, last: date) -> dict:
    """Gift cards issued and cards redeemed in a range of UTC days, both included."""
    period = (shop_id, first.isoformat(), last.isoformat())
    issued = conn.execute(
        """
        SELECT COUNT(*) AS count, COALESCE(SUM(initial_cents), 0) AS cents FROM cards
         WHERE shop_id = ? AND kind = 'gift_card'
           AND substr(created_at, 1, 10) BETWEEN ? AND ?
        """,
        period,
    ).fetchone()
    redeemed = conn.execute(
        """
        SELECT COUNT(*) AS count, COALESCE(SUM(r.applied_cents), 0) AS cents,
               COALESCE(SUM(r.refunded_cents), 0) AS refunded_cents
          FROM redemptions r JOIN cards c ON c.id = r.card_id
         WHERE c.shop_id = ? AND substr(r.created_at, 1, 10) BETWEEN ? AND ?
        """,
        period,
    ).fetchone()
    return {"gift_cards_issued": dict(issued), "redeemed": dict(redeemed)}


def outstanding(conn: sqlite3.Connection, shop_id: int) -> dict:
    """Gift card money that customers can still spend."""
    row = conn.execute(
        """
        SELECT COUNT(*) AS cards, COALESCE(SUM(balance_cents), 0) AS cents FROM cards
         WHERE shop_id = ? AND kind = 'gift_card' AND balance_cents > 0
           AND voided_at IS NULL AND (expires_at IS NULL OR expires_at > ?)
        """,
        (shop_id, clock.now_text()),
    ).fetchone()
    return dict(row)
