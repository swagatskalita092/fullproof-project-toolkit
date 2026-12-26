"""Request bodies and shared parameter types."""

from typing import Annotated, Literal
from zoneinfo import available_timezones

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from .config import MAX_SERIES_WEEKS
from .timeutil import UtcMinute


def _known_timezone(value: str) -> str:
    if value not in available_timezones():
        raise ValueError("unknown time zone, use an IANA name such as Europe/Berlin")
    return value


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=254,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]
TimeZone = Annotated[str, AfterValidator(_known_timezone)]
RowId = Annotated[int, Field(ge=1, le=2**63 - 1)]
HeadCount = Annotated[int, Field(ge=1, le=10_000)]


class CompanyIn(BaseModel):
    name: Name
    admin_name: Name
    admin_email: Email


class UserIn(BaseModel):
    name: Name
    email: Email
    role: Literal["admin", "member"] = "member"


class RoomIn(BaseModel):
    name: Name
    capacity: HeadCount
    timezone: TimeZone


class BookingIn(BaseModel):
    room_id: RowId
    title: Name
    start: UtcMinute
    end: UtcMinute
    attendees: HeadCount = 1


class BookingPatch(BaseModel):
    room_id: RowId | None = None
    title: Name | None = None
    start: UtcMinute | None = None
    end: UtcMinute | None = None
    attendees: HeadCount | None = None


class SeriesIn(BookingIn):
    weeks: int = Field(ge=2, le=MAX_SERIES_WEEKS)
