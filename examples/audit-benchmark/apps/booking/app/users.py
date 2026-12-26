"""Company sign-up and user management."""

import sqlite3

from fastapi import APIRouter, HTTPException, Request

from .auth import AdminUser, Conn, new_key
from .db import transaction
from .schemas import CompanyIn, RowId, UserIn
from .timeutil import now, to_text

router = APIRouter()

USER_COLUMNS = "id, name, email, role, active"


def _user_out(row: sqlite3.Row) -> dict:
    return {**dict(row), "active": bool(row["active"])}


def _find_active_user(conn: sqlite3.Connection, company_id: int, user_id: int) -> sqlite3.Row:
    row = conn.execute(
        f"SELECT {USER_COLUMNS} FROM users WHERE id = ? AND company_id = ? AND active = 1",
        (user_id, company_id),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "User not found")
    return row


def _insert_user(
    conn: sqlite3.Connection, company_id: int, name: str, email: str, role: str
) -> dict:
    """Add a user and return it with its API key, which is shown only this once."""
    key, key_hash = new_key()
    user_id = conn.execute(
        "INSERT INTO users (company_id, name, email, role, key_hash) VALUES (?, ?, ?, ?, ?)",
        (company_id, name, email, role, key_hash),
    ).lastrowid
    return {**_user_out(_find_active_user(conn, company_id, user_id)), "api_key": key}


def _require_another_admin(conn: sqlite3.Connection, company_id: int, user_id: int) -> None:
    other = conn.execute(
        "SELECT 1 FROM users WHERE company_id = ? AND role = 'admin' AND active = 1 AND id != ?",
        (company_id, user_id),
    ).fetchone()
    if other is None:
        raise HTTPException(409, "A company needs at least one active admin")


@router.post("/companies", status_code=201)
def sign_up(body: CompanyIn, conn: Conn) -> dict:
    with transaction(conn):
        company_id = conn.execute(
            "INSERT INTO companies (name, created_at) VALUES (?, ?)", (body.name, to_text(now()))
        ).lastrowid
        admin = _insert_user(conn, company_id, body.admin_name, body.admin_email, "admin")
    return {"id": company_id, "name": body.name, "admin": admin}


@router.get("/users")
def list_users(admin: AdminUser, conn: Conn) -> list[dict]:
    rows = conn.execute(
        f"SELECT {USER_COLUMNS} FROM users WHERE company_id = ? ORDER BY id", (admin.company_id,)
    )
    return [_user_out(row) for row in rows]


@router.post("/users", status_code=201)
def add_user(body: UserIn, admin: AdminUser, conn: Conn) -> dict:
    try:
        with transaction(conn):
            return _insert_user(conn, admin.company_id, body.name, body.email, body.role)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "A user with this email already exists") from None


@router.post("/users/{user_id}/key")
def replace_key(user_id: RowId, admin: AdminUser, conn: Conn, request: Request) -> dict:
    key, key_hash = new_key()
    with transaction(conn):
        row = _find_active_user(conn, admin.company_id, user_id)
        conn.execute("UPDATE users SET key_hash = ? WHERE id = ?", (key_hash, user_id))
    request.app.state.key_cache.forget(user_id)
    return {**_user_out(row), "api_key": key}


@router.delete("/users/{user_id}", status_code=204)
def deactivate_user(user_id: RowId, admin: AdminUser, conn: Conn) -> None:
    with transaction(conn):
        _find_active_user(conn, admin.company_id, user_id)
        _require_another_admin(conn, admin.company_id, user_id)
        conn.execute("UPDATE users SET active = 0 WHERE id = ?", (user_id,))
