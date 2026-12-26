"""Single bookings: create, read, change, cancel."""

import sqlite3
from datetime import datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query

from .auth import Conn, CurrentUser, User
from .config import DEFAULT_PAGE_SIZE, MAX_DAYS_AHEAD, MAX_LENGTH, MAX_PAGE_SIZE, MIN_LENGTH
from .db import transaction
from .schemas import BookingIn, BookingPatch, RowId
from .store import find_booking, find_room, insert_booking, is_taken
from .timeutil import UtcMinute, from_text, now, require_order, to_text

router = APIRouter(prefix="/bookings")


def booking_out(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "room_id": row["room_id"],
        "owner_id": row["owner_id"],
        "series_id": row["series_id"],
        "title": row["title"],
        "attendees": row["attendees"],
        "start": row["start_at"],
        "end": row["end_at"],
        "status": row["status"],
    }


def check_slot(start: datetime, end: datetime) -> None:
    require_order(start, end)
    if not MIN_LENGTH <= end - start <= MAX_LENGTH:
        raise HTTPException(422, "A booking lasts between 15 minutes and 8 hours")
    current = now()
    if start <= current:
        raise HTTPException(422, "A booking must start in the future")
    if start > current + timedelta(days=MAX_DAYS_AHEAD):
        raise HTTPException(422, f"Bookings open {MAX_DAYS_AHEAD} days ahead")


def check_capacity(room: sqlite3.Row, attendees: int) -> None:
    if attendees > room["capacity"]:
        raise HTTPException(422, f"This room holds {room['capacity']} people")


def require_owner(row: sqlite3.Row, user: User) -> None:
    if row["owner_id"] != user.id and not user.is_admin:
        raise HTTPException(403, "Only the owner or an admin can change this")


def cancel_upcoming(
    conn: sqlite3.Connection, column: Literal["room_id", "series_id"], value: int
) -> int:
    """Cancel the bookings of a room or series that have not started; returns how many."""
    return conn.execute(
        f"""
        UPDATE bookings SET status = 'cancelled'
        WHERE {column} = ? AND status = 'confirmed' AND start_at > ?
        """,
        (value, to_text(now())),
    ).rowcount


@router.post("", status_code=201)
def create_booking(body: BookingIn, user: CurrentUser, conn: Conn) -> dict:
    check_slot(body.start, body.end)
    room = find_room(conn, user.company_id, body.room_id, active_only=True)
    check_capacity(room, body.attendees)
    if is_taken(conn, room["id"], body.start, body.end):
        raise HTTPException(409, "The room is already booked at that time")
    with transaction(conn):
        booking_id = insert_booking(conn, user, body, body.start, body.end)
    return booking_out(find_booking(conn, user.company_id, booking_id))


@router.get("")
def list_bookings(
    user: CurrentUser,
    conn: Conn,
    room_id: RowId | None = None,
    from_: Annotated[UtcMinute | None, Query(alias="from")] = None,
    to: UtcMinute | None = None,
    mine: bool = False,
    include_cancelled: bool = False,
    after: RowId | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> dict:
    """The company's bookings in order of start time, one page at a time."""
    require_order(from_, to)
    where, params = ["company_id = ?"], [user.company_id]
    if room_id is not None:
        where.append("room_id = ?")
        params.append(room_id)
    if from_ is not None:
        where.append("end_at > ?")
        params.append(to_text(from_))
    if to is not None:
        where.append("start_at < ?")
        params.append(to_text(to))
    if mine:
        where.append("owner_id = ?")
        params.append(user.id)
    if not include_cancelled:
        where.append("status = 'confirmed'")
    if after is not None:
        last = find_booking(conn, user.company_id, after)
        where.append("start_at > ?")
        params.append(last["start_at"])
    rows = conn.execute(
        f"SELECT * FROM bookings WHERE {' AND '.join(where)} ORDER BY start_at, id LIMIT ?",
        (*params, limit + 1),
    ).fetchall()
    page = rows[:limit]
    return {
        "bookings": [booking_out(row) for row in page],
        "next_after": page[-1]["id"] if len(rows) > limit else None,
    }


@router.get("/{booking_id}")
def get_booking(booking_id: RowId, user: CurrentUser, conn: Conn) -> dict:
    return booking_out(find_booking(conn, user.company_id, booking_id))


@router.patch("/{booking_id}")
def change_booking(booking_id: RowId, body: BookingPatch, user: CurrentUser, conn: Conn) -> dict:
    with transaction(conn):
        row = find_booking(conn, user.company_id, booking_id)
        require_owner(row, user)
        if row["status"] == "cancelled":
            raise HTTPException(409, "The booking is cancelled")
        if from_text(row["start_at"]) <= now():
            raise HTTPException(409, "The booking has already started")

        start = body.start or from_text(row["start_at"])
        end = body.end or from_text(row["end_at"])
        if body.start or body.end:
            check_slot(start, end)
        room = find_room(conn, user.company_id, body.room_id or row["room_id"], active_only=True)
        title = body.title or row["title"]
        attendees = body.attendees or row["attendees"]
        check_capacity(room, attendees)
        if is_taken(conn, room["id"], start, end, ignore_booking=booking_id):
            raise HTTPException(409, "The room is already booked at that time")

        conn.execute(
            """
            UPDATE bookings
            SET room_id = ?, title = ?, attendees = ?, start_at = ?, end_at = ?
            WHERE id = ?
            """,
            (room["id"], title, attendees, to_text(start), to_text(end), booking_id),
        )
        return booking_out(find_booking(conn, user.company_id, booking_id))


@router.post("/{booking_id}/cancel")
def cancel_booking(booking_id: RowId, user: CurrentUser, conn: Conn) -> dict:
    """Cancel a booking that has not started. Cancelling it again changes nothing."""
    with transaction(conn):
        row = find_booking(conn, user.company_id, booking_id)
        require_owner(row, user)
        if row["status"] == "confirmed":
            if from_text(row["start_at"]) <= now():
                raise HTTPException(409, "The booking has already started")
            conn.execute("UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,))
        return booking_out(find_booking(conn, user.company_id, booking_id))
