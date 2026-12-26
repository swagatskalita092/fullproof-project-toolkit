"""Shops and their API keys.

Only a hash of each key is stored. Every request carries a key, so keys that
were found valid are remembered in memory.
"""

import hashlib
import secrets
import sqlite3
import threading

from app.db import write_transaction
from app.errors import Conflict, NotFound, Unauthorized


def _new_key() -> str:
    return "shop_" + secrets.token_urlsafe(32)


def _hash_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


class ShopDirectory:
    def __init__(self) -> None:
        self._known_keys: dict[str, int] = {}
        self._lock = threading.Lock()

    def create(self, conn: sqlite3.Connection, name: str) -> dict:
        api_key = _new_key()
        with write_transaction(conn):
            cursor = conn.execute(
                "INSERT INTO shops (name, key_hash) VALUES (?, ?)", (name, _hash_key(api_key))
            )
        return {"id": cursor.lastrowid, "name": name, "api_key": api_key}

    def authenticate(self, conn: sqlite3.Connection, api_key: str) -> int:
        """Return the id of the shop that owns the key."""
        key_hash = _hash_key(api_key)
        with self._lock:
            shop_id = self._known_keys.get(key_hash)
            if shop_id is None:
                row = conn.execute(
                    "SELECT id FROM shops WHERE key_hash = ? AND active = 1", (key_hash,)
                ).fetchone()
                if row is None:
                    raise Unauthorized("unknown API key")
                shop_id = self._known_keys[key_hash] = row["id"]
        return shop_id

    def rotate_key(self, conn: sqlite3.Connection, shop_id: int) -> dict:
        api_key = _new_key()
        with self._lock, write_transaction(conn):
            shop = self._get(conn, shop_id)
            if not shop["active"]:
                raise Conflict("shop is deactivated")
            conn.execute(
                "UPDATE shops SET key_hash = ? WHERE id = ?", (_hash_key(api_key), shop_id)
            )
        return {"id": shop_id, "name": shop["name"], "api_key": api_key}

    def deactivate(self, conn: sqlite3.Connection, shop_id: int) -> dict:
        with self._lock:
            with write_transaction(conn):
                shop = self._get(conn, shop_id)
                conn.execute("UPDATE shops SET active = 0 WHERE id = ?", (shop_id,))
            self._forget(shop_id)
        return {"id": shop_id, "name": shop["name"], "active": False}

    def _forget(self, shop_id: int) -> None:
        self._known_keys = {
            key_hash: owner for key_hash, owner in self._known_keys.items() if owner != shop_id
        }

    @staticmethod
    def _get(conn: sqlite3.Connection, shop_id: int) -> sqlite3.Row:
        row = conn.execute("SELECT * FROM shops WHERE id = ?", (shop_id,)).fetchone()
        if row is None:
            raise NotFound("shop not found")
        return row
