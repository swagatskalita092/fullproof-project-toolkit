"""Registration, login and the current user."""

import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .errors import ApiError
from .schemas import Login, Registration
from .security import DUMMY_HASH, hash_password, hash_token, new_token, verify_password

router = APIRouter()
Credentials = Annotated[
    HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
]


def current_user(request: Request, credentials: Credentials) -> sqlite3.Row:
    if credentials is not None:
        with request.app.state.db.read() as conn:
            user = conn.execute(
                "SELECT users.id, users.email FROM sessions"
                " JOIN users ON users.id = sessions.user_id WHERE token_hash = ?",
                (hash_token(credentials.credentials),),
            ).fetchone()
        if user is not None:
            return user
    raise ApiError(401, "please log in")


CurrentUser = Annotated[sqlite3.Row, Depends(current_user)]


@router.post("/users", status_code=201)
def register(request: Request, body: Registration):
    password_hash = hash_password(body.password)
    try:
        with request.app.state.db.write() as conn:
            user_id = conn.execute(
                "INSERT INTO users (email, password_hash) VALUES (?, ?)",
                (body.email, password_hash),
            ).lastrowid
    except sqlite3.IntegrityError:
        raise ApiError(409, "this email is already registered") from None
    return {"id": user_id, "email": body.email}


@router.post("/sessions", status_code=201)
def log_in(request: Request, body: Login):
    with request.app.state.db.read() as conn:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (body.email,)).fetchone()
    stored = user["password_hash"] if user else DUMMY_HASH
    if not verify_password(body.password, stored) or user is None:
        raise ApiError(401, "wrong email or password")
    token = new_token()
    with request.app.state.db.write() as conn:
        conn.execute("INSERT INTO sessions VALUES (?, ?)", (hash_token(token), user["id"]))
    return {"token": token}


@router.delete("/sessions/current", status_code=204)
def log_out(request: Request, user: CurrentUser, credentials: Credentials):
    digest = hash_token(credentials.credentials)
    with request.app.state.db.write() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (digest,))
