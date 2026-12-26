"""Files and their versions: upload, listing, download, deletion."""

import sqlite3
from typing import Annotated, BinaryIO, Callable

from fastapi import APIRouter, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from .accounts import CurrentUser
from .database import utc_now
from .errors import ApiError, not_found
from .schemas import FileName, Id
from .storage import BlobStorage, StagedUpload, iterate
from .teams import require_role

router = APIRouter()


def find_file(
    conn: sqlite3.Connection, file_id: int, user_id: int, minimum: str
) -> sqlite3.Row:
    """Load a file for a member of its team who has at least the given role."""
    file = conn.execute("SELECT * FROM files WHERE id = ?", (file_id,)).fetchone()
    if file is None:
        raise not_found("file")
    require_role(conn, file["team_id"], user_id, minimum, what="file")
    return file


def describe(file: sqlite3.Row) -> dict:
    fields = ("id", "team_id", "name", "size", "version", "updated_at")
    return {**{field: file[field] for field in fields}, "sha256": file["digest"]}


def open_content(storage: BlobStorage, digest: str) -> BinaryIO:
    try:
        return storage.open(digest)
    except FileNotFoundError:
        raise not_found("content") from None


def download_response(name: str, size: int, handle: BinaryIO) -> StreamingResponse:
    quoted = name.replace('"', "'")
    headers = {
        "Content-Disposition": f'attachment; filename="{quoted}"',
        "Content-Length": str(size),
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
    }
    return StreamingResponse(
        iterate(handle), media_type="application/octet-stream", headers=headers
    )


async def receive(request: Request, save: Callable[[StagedUpload], dict]) -> dict:
    """Stream the request body to disk, then hand it to save in a worker thread."""
    limit = request.app.state.settings.max_upload_bytes
    upload = StagedUpload(request.app.state.storage.incoming)
    try:
        async for chunk in request.stream():
            if upload.size + len(chunk) > limit:
                raise ApiError(413, f"a file can have at most {limit} bytes")
            upload.write(chunk)
        await run_in_threadpool(upload.finish)
        return await run_in_threadpool(save, upload)
    finally:
        upload.discard()


def add_version(
    request: Request, conn: sqlite3.Connection, file: sqlite3.Row, upload: StagedUpload, user_id: int
) -> None:
    """Keep the upload as the version that the file row now describes."""
    used = conn.execute(
        "SELECT COALESCE(SUM(versions.size), 0) FROM versions"
        " JOIN files ON files.id = versions.file_id WHERE files.team_id = ?",
        (file["team_id"],),
    ).fetchone()[0]
    if used + upload.size > request.app.state.settings.team_quota_bytes:
        raise ApiError(507, "the team has no space left for this file")
    conn.execute(
        "INSERT INTO versions (file_id, number, digest, size, uploaded_by, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (file["id"], file["version"], upload.digest, upload.size, user_id, file["updated_at"]),
    )
    request.app.state.storage.publish(upload)


@router.post("/teams/{team_id}/files", status_code=201)
async def upload_file(request: Request, team_id: Id, name: FileName, user: CurrentUser):
    db = request.app.state.db

    def check_access() -> None:
        with db.read() as conn:
            require_role(conn, team_id, user["id"], "editor")

    def save(upload: StagedUpload) -> dict:
        with db.write() as conn:
            require_role(conn, team_id, user["id"], "editor")
            try:
                file_id = conn.execute(
                    "INSERT INTO files (team_id, name, digest, size, version, updated_at)"
                    " VALUES (?, ?, ?, ?, 1, ?)",
                    (team_id, name, upload.digest, upload.size, utc_now().isoformat()),
                ).lastrowid
            except sqlite3.IntegrityError:
                raise ApiError(409, "the team already has a file with this name") from None
            file = find_file(conn, file_id, user["id"], "editor")
            add_version(request, conn, file, upload, user["id"])
        return describe(file)

    await run_in_threadpool(check_access)
    return await receive(request, save)


@router.put("/files/{file_id}/content")
async def upload_version(request: Request, file_id: Id, user: CurrentUser):
    db = request.app.state.db

    def check_access() -> None:
        with db.read() as conn:
            find_file(conn, file_id, user["id"], "editor")

    def save(upload: StagedUpload) -> dict:
        with db.write() as conn:
            find_file(conn, file_id, user["id"], "editor")
            conn.execute(
                "UPDATE files SET digest = ?, size = ?, version = version + 1, updated_at = ?"
                " WHERE id = ?",
                (upload.digest, upload.size, utc_now().isoformat(), file_id),
            )
            file = find_file(conn, file_id, user["id"], "editor")
            add_version(request, conn, file, upload, user["id"])
        return describe(file)

    await run_in_threadpool(check_access)
    return await receive(request, save)


@router.get("/teams/{team_id}/files")
def list_files(
    request: Request, team_id: Id, user: CurrentUser, q: Annotated[str, Query(max_length=200)] = ""
):
    with request.app.state.db.read() as conn:
        require_role(conn, team_id, user["id"], "viewer")
        rows = conn.execute(
            "SELECT * FROM files WHERE team_id = ? AND instr(casefold(name), ?) > 0 ORDER BY name",
            (team_id, q.casefold()),
        ).fetchall()
    return {"files": [describe(row) for row in rows]}


@router.get("/files/{file_id}/content")
def download_file(request: Request, file_id: Id, user: CurrentUser):
    with request.app.state.db.read() as conn:
        file = find_file(conn, file_id, user["id"], "viewer")
        handle = open_content(request.app.state.storage, file["digest"])
    return download_response(file["name"], file["size"], handle)


@router.get("/files/{file_id}/versions")
def list_versions(request: Request, file_id: Id, user: CurrentUser):
    with request.app.state.db.read() as conn:
        find_file(conn, file_id, user["id"], "viewer")
        rows = conn.execute(
            "SELECT versions.id, number, size, digest AS sha256, users.email AS uploaded_by,"
            " created_at FROM versions JOIN users ON users.id = versions.uploaded_by"
            " WHERE file_id = ? ORDER BY number DESC",
            (file_id,),
        ).fetchall()
    return {"versions": [dict(row) for row in rows]}


@router.get("/files/{file_id}/versions/{version_id}/content")
def download_version(request: Request, file_id: Id, version_id: Id, user: CurrentUser):
    with request.app.state.db.read() as conn:
        file = find_file(conn, file_id, user["id"], "viewer")
        version = conn.execute("SELECT * FROM versions WHERE id = ?", (version_id,)).fetchone()
        if version is None:
            raise not_found("version")
        handle = open_content(request.app.state.storage, version["digest"])
    return download_response(file["name"], version["size"], handle)


@router.delete("/files/{file_id}", status_code=204)
def delete_file(request: Request, file_id: Id, user: CurrentUser):
    db = request.app.state.db
    with db.write() as conn:
        find_file(conn, file_id, user["id"], "editor")
        rows = conn.execute(
            "SELECT DISTINCT digest FROM versions WHERE file_id = ?", (file_id,)
        ).fetchall()
        conn.execute("DELETE FROM files WHERE id = ?", (file_id,))
    # Holding the write lock keeps new uploads out while contents are removed.
    with db.write() as conn:
        for row in rows:
            used = conn.execute(
                "SELECT 1 FROM files WHERE digest = ? LIMIT 1", (row["digest"],)
            ).fetchone()
            if used is None:
                request.app.state.storage.delete(row["digest"])
