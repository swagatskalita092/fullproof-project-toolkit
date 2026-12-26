"""Issuing, looking up, listing and voiding gift cards and vouchers."""

import sqlite3
from datetime import datetime

from app import clock, codes
from app.db import write_transaction
from app.errors import NotFound


def status_of(card: sqlite3.Row) -> str:
    if card["voided_at"] is not None:
        return "voided"
    if card["expires_at"] is not None and card["expires_at"] <= clock.now_text():
        return "expired"
    left = card["balance_cents"] if card["kind"] == "gift_card" else card["uses_left"]
    return "active" if left > 0 else "used_up"


def to_public(card: sqlite3.Row) -> dict:
    public = {
        "code": codes.display(card["code"]),
        "kind": card["kind"],
        "status": status_of(card),
        "expires_at": card["expires_at"],
        "created_at": card["created_at"],
    }
    if card["kind"] == "gift_card":
        public["initial_cents"] = card["initial_cents"]
        public["balance_cents"] = card["balance_cents"]
    else:
        public["percent"] = card["percent"]
        public["uses_left"] = card["uses_left"]
    return public


def find(conn: sqlite3.Connection, shop_id: int, code: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM cards WHERE code = ? AND shop_id = ?",
        (codes.normalise(code), shop_id),
    ).fetchone()
    if row is None:
        raise NotFound("card not found")
    return row


def _insert(
    conn: sqlite3.Connection, shop_id: int, kind: str, expires_at: datetime | None,
    created_at: str, cents: int | None = None, percent: int | None = None,
    uses: int | None = None,
) -> sqlite3.Row:
    return conn.execute(
        """
        INSERT INTO cards (shop_id, code, kind, initial_cents, balance_cents, percent,
                           uses_left, expires_at, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING *
        """,
        (shop_id, codes.generate(), kind, cents, cents, percent, uses,
         clock.to_text(expires_at) if expires_at else None, created_at),
    ).fetchone()


def issue_gift_cards(
    conn: sqlite3.Connection, shop_id: int, amount_cents: int, count: int,
    expires_at: datetime | None,
) -> list[dict]:
    """Issue a batch of equal gift cards: either all of them or none."""
    created_at = clock.now_text()
    with write_transaction(conn):
        rows = [
            _insert(conn, shop_id, "gift_card", expires_at, created_at, cents=amount_cents)
            for _ in range(count)
        ]
    return [to_public(row) for row in rows]


def issue_voucher(
    conn: sqlite3.Connection, shop_id: int, percent: int, max_uses: int,
    expires_at: datetime | None,
) -> dict:
    with write_transaction(conn):
        row = _insert(conn, shop_id, "voucher", expires_at, clock.now_text(),
                      percent=percent, uses=max_uses)
    return to_public(row)


def list_page(
    conn: sqlite3.Connection, shop_id: int, limit: int, cursor: datetime | None
) -> dict:
    """One page of the shop's cards, newest first."""
    sql = "SELECT * FROM cards WHERE shop_id = ?"
    params: list = [shop_id]
    if cursor is not None:
        sql += " AND created_at < ?"
        params.append(clock.to_text(cursor))
    sql += " ORDER BY created_at DESC, id DESC LIMIT ?"
    # One extra row tells whether there is a next page.
    rows = conn.execute(sql, (*params, limit + 1)).fetchall()
    page = rows[:limit]
    return {
        "cards": [to_public(row) for row in page],
        "next_cursor": page[-1]["created_at"] if len(rows) > limit else None,
    }


def void(conn: sqlite3.Connection, shop_id: int, code: str) -> dict:
    """Block a card for good. Voiding it again changes nothing."""
    with write_transaction(conn):
        card = find(conn, shop_id, code)
        conn.execute(
            "UPDATE cards SET voided_at = ? WHERE id = ? AND voided_at IS NULL",
            (clock.now_text(), card["id"]),
        )
    return to_public(find(conn, shop_id, code))
