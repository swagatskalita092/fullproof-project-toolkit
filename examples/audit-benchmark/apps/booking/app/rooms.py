"""Rooms: management and the daily schedule."""

import sqlite3
from datetime import date

from fastapi import APIRouter, HTTPException

from .auth import AdminUser, Conn, CurrentUser
from .bookings import cancel_upcoming
from .db import transaction
from .schemas import RoomIn, RowId
from .store import find_room
from .timeutil import local_day, to_local, to_text

router = APIRouter(prefix="/rooms")


def _room_out(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "capacity": row["capacity"],
        "timezone": row["timezone"],
        "active": bool(row["active"]),
    }


@router.get("")
def list_rooms(user: CurrentUser, conn: Conn, include_retired: bool = False) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM rooms WHERE company_id = ? AND (active = 1 OR ?) ORDER BY name, id",
        (user.company_id, include_retired),
    )
    return [_room_out(row) for row in rows]


@router.post("", status_code=201)
def add_room(body: RoomIn, admin: AdminUser, conn: Conn) -> dict:
    try:
        with transaction(conn):
            room_id = conn.execute(
                "INSERT INTO rooms (company_id, name, capacity, timezone) VALUES (?, ?, ?, ?)",
                (admin.company_id, body.name, body.capacity, body.timezone),
            ).lastrowid
            return _room_out(find_room(conn, admin.company_id, room_id))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "A room with this name already exists") from None


@router.get("/{room_id}")
def get_room(room_id: RowId, user: CurrentUser, conn: Conn) -> dict:
    return _room_out(find_room(conn, user.company_id, room_id))


@router.delete("/{room_id}")
def retire_room(room_id: RowId, admin: AdminUser, conn: Conn) -> dict:
    """Take a room out of use and cancel the bookings in it that have not started."""
    with transaction(conn):
        find_room(conn, admin.company_id, room_id, active_only=True)
        cancelled = cancel_upcoming(conn, "room_id", room_id)
        conn.execute("UPDATE rooms SET active = 0 WHERE id = ?", (room_id,))
    return {"cancelled_bookings": cancelled}


@router.get("/{room_id}/schedule")
def room_schedule(room_id: RowId, day: date, user: CurrentUser, conn: Conn) -> dict:
    """Everything booked in a room on one calendar day, in the room's own time zone."""
    room = conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
    if room is None:
        raise HTTPException(404, "Room not found")
    day_start, day_end = local_day(day, room["timezone"])
    rows = conn.execute(
        """
        SELECT b.id, b.title, b.start_at, b.end_at, u.name AS owner
        FROM bookings b JOIN users u ON u.id = b.owner_id
        WHERE b.room_id = ? AND b.status = 'confirmed' AND b.start_at < ? AND b.end_at > ?
        ORDER BY b.start_at
        """,
        (room_id, to_text(day_end), to_text(day_start)),
    )
    return {
        "room": room["name"],
        "timezone": room["timezone"],
        "day": day.isoformat(),
        "bookings": [
            {
                "id": row["id"],
                "title": row["title"],
                "owner": row["owner"],
                "start": to_local(row["start_at"], room["timezone"]),
                "end": to_local(row["end_at"], room["timezone"]),
            }
            for row in rows
        ],
    }
