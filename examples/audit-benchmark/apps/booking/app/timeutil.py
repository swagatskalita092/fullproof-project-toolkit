"""Time handling.

Instants are stored as UTC text in one fixed format (`2027-03-01T09:00:00Z`),
so comparing the text in SQL is the same as comparing the instants.
"""

from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from pydantic import AfterValidator


def now() -> datetime:
    return datetime.now(timezone.utc)


def to_text(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def from_text(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _utc_minute(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("time must include a UTC offset, for example 2027-03-01T09:00:00Z")
    if value.second or value.microsecond:
        raise ValueError("time must be a whole minute")
    try:
        return value.astimezone(timezone.utc)
    except OverflowError:
        raise ValueError("time is out of range") from None


UtcMinute = Annotated[datetime, AfterValidator(_utc_minute)]


def require_order(start: datetime | None, end: datetime | None) -> None:
    if start is not None and end is not None and end <= start:
        raise HTTPException(422, "The end must be after the start")


def local_day(day: date, tz_name: str) -> tuple[datetime, datetime]:
    """The first instant of a calendar day in a time zone, and of the day after it."""
    tz = ZoneInfo(tz_name)
    try:
        start = datetime.combine(day, time.min, tz)
        end = datetime.combine(day + timedelta(days=1), time.min, tz)
        return start.astimezone(timezone.utc), end.astimezone(timezone.utc)
    except OverflowError:
        raise HTTPException(422, "Day is out of range") from None


def to_local(value: str, tz_name: str) -> str:
    return from_text(value).astimezone(ZoneInfo(tz_name)).isoformat(timespec="seconds")


def weekly(start: datetime, end: datetime, weeks: int) -> list[tuple[datetime, datetime]]:
    """The given slot, repeated once a week for `weeks` weeks."""
    length = end - start
    starts = [start + timedelta(weeks=n) for n in range(weeks)]
    return [(s, s + length) for s in starts]
