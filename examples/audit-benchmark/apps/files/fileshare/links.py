"""Share links: download a file without an account."""

import sqlite3
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Header, Request

from .accounts import CurrentUser
from .database import utc_now
from .errors import ApiError, not_found
from .files import download_response, find_file, open_content
from .schemas import Id, NewLink
from .security import hash_password, new_token, verify_password

router = APIRouter()


def to_utc(moment: datetime) -> datetime:
    return moment.replace(tzinfo=timezone.utc)


def describe(link: sqlite3.Row) -> dict:
    fields = ("id", "expires_at", "max_downloads", "downloads")
    return {
        **{field: link[field] for field in fields},
        "path": f"/s/{link['token']}",
        "has_password": link["password_hash"] is not None,
    }


@router.post("/files/{file_id}/links", status_code=201)
def create_link(request: Request, file_id: Id, body: NewLink, user: CurrentUser):
    expires_at = to_utc(body.expires_at) if body.expires_at else None
    if expires_at is not None and expires_at <= utc_now():
        raise ApiError(422, "expires_at must be in the future")
    password_hash = hash_password(body.password) if body.password else None
    expiry_text = expires_at.isoformat() if expires_at else None
    with request.app.state.db.write() as conn:
        find_file(conn, file_id, user["id"], "editor")
        link = conn.execute(
            "INSERT INTO links (file_id, token, password_hash, expires_at, max_downloads)"
            " VALUES (?, ?, ?, ?, ?) RETURNING *",
            (file_id, new_token(), password_hash, expiry_text, body.max_downloads),
        ).fetchone()
    return describe(link)


@router.get("/files/{file_id}/links")
def list_links(request: Request, file_id: Id, user: CurrentUser):
    with request.app.state.db.read() as conn:
        find_file(conn, file_id, user["id"], "editor")
        rows = conn.execute(
            "SELECT * FROM links WHERE file_id = ? ORDER BY id", (file_id,)
        ).fetchall()
    return {"links": [describe(row) for row in rows]}


@router.delete("/files/{file_id}/links/{link_id}", status_code=204)
def revoke_link(request: Request, file_id: Id, link_id: Id, user: CurrentUser):
    with request.app.state.db.write() as conn:
        find_file(conn, file_id, user["id"], "editor")
        deleted = conn.execute(
            "DELETE FROM links WHERE id = ? AND file_id = ?", (link_id, file_id)
        ).rowcount
    if not deleted:
        raise not_found("link")


def check_usable(link: sqlite3.Row, password: str | None) -> None:
    if link["expires_at"] and datetime.fromisoformat(link["expires_at"]) <= utc_now():
        raise ApiError(410, "this link has expired")
    if link["max_downloads"] is not None and link["downloads"] >= link["max_downloads"]:
        raise ApiError(410, "this link has reached its download limit")
    if link["password_hash"] is not None:
        if password is None:
            raise ApiError(401, "this link needs a password")
        if not verify_password(password, link["password_hash"]):
            raise ApiError(403, "wrong password")


@router.get("/s/{token}")
def download_shared(
    request: Request,
    token: str,
    x_link_password: Annotated[str | None, Header(max_length=200)] = None,
):
    db = request.app.state.db
    with db.read() as conn:
        link = conn.execute("SELECT * FROM links WHERE token = ?", (token,)).fetchone()
    if link is None:
        raise not_found("link")
    check_usable(link, x_link_password)
    with db.write() as conn:
        file = conn.execute(
            "SELECT files.* FROM files JOIN links ON links.file_id = files.id WHERE links.id = ?",
            (link["id"],),
        ).fetchone()
        if file is None:
            raise not_found("link")
        handle = open_content(request.app.state.storage, file["digest"])
        conn.execute("UPDATE links SET downloads = downloads + 1 WHERE id = ?", (link["id"],))
    return download_response(file["name"], file["size"], handle)
