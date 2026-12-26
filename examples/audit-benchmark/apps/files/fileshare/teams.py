"""Teams and their members."""

import sqlite3

from fastapi import APIRouter, Request

from .accounts import CurrentUser
from .errors import ApiError, not_found
from .schemas import Id, NewMember, NewTeam

router = APIRouter(prefix="/teams")
RANK = {"viewer": 1, "editor": 2, "owner": 3}


def find_role(conn: sqlite3.Connection, team_id: int, user_id: int) -> str | None:
    row = conn.execute(
        "SELECT role FROM members WHERE team_id = ? AND user_id = ?", (team_id, user_id)
    ).fetchone()
    return row["role"] if row else None


def require_role(
    conn: sqlite3.Connection, team_id: int, user_id: int, minimum: str, what: str = "team"
) -> None:
    """To people outside the team, the team and its files do not exist."""
    role = find_role(conn, team_id, user_id)
    if role is None:
        raise not_found(what)
    if RANK[role] < RANK[minimum]:
        raise ApiError(403, f"this needs the role {minimum}")


@router.post("", status_code=201)
def create_team(request: Request, body: NewTeam, user: CurrentUser):
    with request.app.state.db.write() as conn:
        team_id = conn.execute("INSERT INTO teams (name) VALUES (?)", (body.name,)).lastrowid
        conn.execute("INSERT INTO members VALUES (?, ?, 'owner')", (team_id, user["id"]))
    return {"id": team_id, "name": body.name, "role": "owner"}


@router.get("")
def list_teams(request: Request, user: CurrentUser):
    with request.app.state.db.read() as conn:
        rows = conn.execute(
            "SELECT teams.id, teams.name, members.role FROM teams"
            " JOIN members ON members.team_id = teams.id"
            " WHERE members.user_id = ? ORDER BY teams.id",
            (user["id"],),
        ).fetchall()
    return {"teams": [dict(row) for row in rows]}


@router.get("/{team_id}/members")
def list_members(request: Request, team_id: Id, user: CurrentUser):
    with request.app.state.db.read() as conn:
        require_role(conn, team_id, user["id"], "viewer")
        rows = conn.execute(
            "SELECT users.id, users.email, members.role FROM members"
            " JOIN users ON users.id = members.user_id"
            " WHERE members.team_id = ? ORDER BY users.email",
            (team_id,),
        ).fetchall()
    return {"members": [dict(row) for row in rows]}


@router.post("/{team_id}/members", status_code=201)
def add_member(request: Request, team_id: Id, body: NewMember, user: CurrentUser):
    with request.app.state.db.write() as conn:
        require_role(conn, team_id, user["id"], "owner")
        invited = conn.execute(
            "SELECT id, email FROM users WHERE email = ?", (body.email,)
        ).fetchone()
        if invited is None:
            raise not_found("user")
        if find_role(conn, team_id, invited["id"]) is not None:
            raise ApiError(409, "already a member of this team")
        conn.execute("INSERT INTO members VALUES (?, ?, ?)", (team_id, invited["id"], body.role))
    return {**dict(invited), "role": body.role}


@router.delete("/{team_id}/members/{user_id}", status_code=204)
def remove_member(request: Request, team_id: Id, user_id: Id, user: CurrentUser):
    with request.app.state.db.write() as conn:
        leaving = user_id == user["id"]
        require_role(conn, team_id, user["id"], "viewer" if leaving else "owner")
        role = find_role(conn, team_id, user_id)
        if role is None:
            raise not_found("member")
        owners = conn.execute(
            "SELECT COUNT(*) FROM members WHERE team_id = ? AND role = 'owner'", (team_id,)
        ).fetchone()[0]
        if role == "owner" and owners == 1:
            raise ApiError(409, "a team needs at least one owner")
        conn.execute("DELETE FROM members WHERE team_id = ? AND user_id = ?", (team_id, user_id))
