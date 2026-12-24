"""Who is calling (R6 in RISKS.md).

Each user has a random token. Only its SHA-256 hash is stored, which is fine
for a 256-bit random value (it would not be for a password). The tenant, the
user and the role always come from the token, never from the request, so a
caller cannot claim to be someone else.
"""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass

from . import tenancy

ROLES = ("admin", "member")


@dataclass(frozen=True)
class Caller:
    tenant_id: str
    user_id: str
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_user(tenant_id: str, user_id: str, role: str = "member", valid_days: float = 30) -> str:
    """Create a user, or replace the token of an existing one. Returns the
    token, which is shown once and cannot be read back."""
    if role not in ROLES:
        raise ValueError(f"role must be one of {ROLES}")
    if not tenant_id or not user_id:
        raise ValueError("tenant and user must not be empty")
    token = secrets.token_urlsafe(32)
    with tenancy.connect() as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO users (tenant_id, user_id, role, token_hash, expires_at) "
            "VALUES (%s, %s, %s, %s, now() + %s * interval '1 day') "
            "ON CONFLICT (tenant_id, user_id) DO UPDATE SET "
            "role = EXCLUDED.role, token_hash = EXCLUDED.token_hash, expires_at = EXCLUDED.expires_at",
            (tenant_id, user_id, role, _hash(token), valid_days),
        )
    return token


def authenticate(token: str) -> Caller | None:
    with tenancy.connect() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT tenant_id, user_id, role FROM users WHERE token_hash = %s AND expires_at > now()", (_hash(token),)
        )
        row = cur.fetchone()
    return Caller(*row) if row else None


def user_exists(tenant_id: str, user_id: str) -> bool:
    with tenancy.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM users WHERE tenant_id = %s AND user_id = %s", (tenant_id, user_id))
        return cur.fetchone() is not None
