"""Stored answers for requests sent with an Idempotency-Key header.

Both functions must be called inside the write transaction of the operation, so
that an operation and its stored answer are saved together.
"""

import json
import sqlite3

from app.errors import Conflict


def find_answer(
    conn: sqlite3.Connection, shop_id: int, key: str | None, request: dict
) -> dict | None:
    if key is None:
        return None
    row = conn.execute(
        "SELECT request, response FROM idempotency_keys WHERE shop_id = ? AND key = ?",
        (shop_id, key),
    ).fetchone()
    if row is None:
        return None
    if row["request"] != json.dumps(request, sort_keys=True):
        raise Conflict("this Idempotency-Key was used for a different request")
    return json.loads(row["response"])


def save_answer(
    conn: sqlite3.Connection, shop_id: int, key: str | None, request: dict, response: dict
) -> None:
    if key is not None:
        conn.execute(
            "INSERT INTO idempotency_keys (shop_id, key, request, response) VALUES (?, ?, ?, ?)",
            (shop_id, key, json.dumps(request, sort_keys=True), json.dumps(response)),
        )
