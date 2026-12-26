"""API keys and the current user."""

import hashlib
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request

from .config import KEY_CACHE_SECONDS
from .db import get_conn


@dataclass(frozen=True)
class User:
    id: int
    company_id: int
    name: str
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


def new_key() -> tuple[str, str]:
    """A fresh API key and the hash that is stored for it."""
    key = secrets.token_urlsafe(32)
    return key, hash_key(key)


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


class KeyCache:
    """Remembers who a key belongs to, so most requests skip the user lookup."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: dict[str, tuple[User, float]] = {}

    def resolve(self, conn: sqlite3.Connection, key_hash: str) -> User | None:
        with self._lock:
            entry = self._entries.get(key_hash)
            if entry and entry[1] > time.monotonic():
                return entry[0]
            row = conn.execute(
                "SELECT id, company_id, name, role FROM users WHERE key_hash = ? AND active = 1",
                (key_hash,),
            ).fetchone()
            if row is None:
                self._entries.pop(key_hash, None)
                return None
            user = User(**dict(row))
            self._entries[key_hash] = (user, time.monotonic() + KEY_CACHE_SECONDS)
            return user

    def forget(self, user_id: int) -> None:
        with self._lock:
            self._entries = {k: v for k, v in self._entries.items() if v[0].id != user_id}


Conn = Annotated[sqlite3.Connection, Depends(get_conn)]


def current_user(
    request: Request, conn: Conn, x_api_key: Annotated[str | None, Header()] = None
) -> User:
    if x_api_key:
        user = request.app.state.key_cache.resolve(conn, hash_key(x_api_key))
        if user is not None:
            return user
    raise HTTPException(401, "Missing or invalid API key")


CurrentUser = Annotated[User, Depends(current_user)]


def admin_user(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(403, "Only admins can do this")
    return user


AdminUser = Annotated[User, Depends(admin_user)]
