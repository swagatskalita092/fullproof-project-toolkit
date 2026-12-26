"""Weekly series: one request that books the same slot for several weeks."""

from fastapi import APIRouter, HTTPException

from .auth import Conn, CurrentUser
from .bookings import booking_out, cancel_upcoming, check_capacity, check_slot, require_owner
from .db import transaction
from .schemas import RowId, SeriesIn
from .store import find_booking, find_room, insert_booking, is_taken
from .timeutil import now, to_text, weekly

router = APIRouter(prefix="/series")


@router.post("", status_code=201)
def create_series(body: SeriesIn, user: CurrentUser, conn: Conn) -> dict:
    """Book every week of the series, or nothing if any week is taken."""
    check_slot(body.start, body.end)
    with transaction(conn):
        room = find_room(conn, user.company_id, body.room_id, active_only=True)
        check_capacity(room, body.attendees)
        slots = weekly(body.start, body.end, body.weeks)
        taken = [to_text(start) for start, end in slots if is_taken(conn, room["id"], start, end)]
        if taken:
            raise HTTPException(
                409, {"message": "The room is already booked in some weeks", "taken": taken}
            )
        series_id = conn.execute(
            "INSERT INTO series (company_id, owner_id, created_at) VALUES (?, ?, ?)",
            (user.company_id, user.id, to_text(now())),
        ).lastrowid
        ids = [insert_booking(conn, user, body, start, end, series_id) for start, end in slots]
        bookings = [booking_out(find_booking(conn, user.company_id, id_)) for id_ in ids]
    return {"id": series_id, "bookings": bookings}


@router.post("/{series_id}/cancel")
def cancel_series(series_id: RowId, user: CurrentUser, conn: Conn) -> dict:
    """Cancel the weeks that have not started yet; earlier weeks stay as they are."""
    with transaction(conn):
        row = conn.execute(
            "SELECT * FROM series WHERE id = ? AND company_id = ?", (series_id, user.company_id)
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Series not found")
        require_owner(row, user)
        cancelled = cancel_upcoming(conn, "series_id", series_id)
    return {"cancelled_bookings": cancelled}
