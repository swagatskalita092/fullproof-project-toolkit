"""Queries shared by the room, booking and series endpoints."""

import sqlite3
from datetime import datetime

from fastapi import HTTPException

from .auth import User
from .schemas import BookingIn
from .timeutil import to_text


def find_room(
    conn: sqlite3.Connection, company_id: int, room_id: int, active_only: bool = False
) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM rooms WHERE id = ? AND company_id = ?", (room_id, company_id)
    ).fetchone()
    if row is None or (active_only and not row["active"]):
        raise HTTPException(404, "Room not found")
    return row


def find_booking(conn: sqlite3.Connection, company_id: int, booking_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM bookings WHERE id = ? AND company_id = ?", (booking_id, company_id)
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Booking not found")
    return row


def is_taken(
    conn: sqlite3.Connection,
    room_id: int,
    start: datetime,
    end: datetime,
    ignore_booking: int | None = None,
) -> bool:
    """Whether a confirmed booking overlaps the slot. Back-to-back bookings do not overlap."""
    row = conn.execute(
        """
        SELECT 1 FROM bookings
        WHERE room_id = ? AND status = 'confirmed' AND start_at < ? AND end_at > ?
          AND id IS NOT ?
        """,
        (room_id, to_text(end), to_text(start), ignore_booking),
    ).fetchone()
    return row is not None


def insert_booking(
    conn: sqlite3.Connection,
    user: User,
    body: BookingIn,
    start: datetime,
    end: datetime,
    series_id: int | None = None,
) -> int:
    return conn.execute(
        """
        INSERT INTO bookings
            (company_id, owner_id, room_id, title, attendees, series_id, start_at, end_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            *(user.company_id, user.id, body.room_id, body.title, body.attendees, series_id),
            *(to_text(start), to_text(end)),
        ),
    ).lastrowid
