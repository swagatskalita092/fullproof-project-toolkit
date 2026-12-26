"""Current time and the text form in which times are stored and returned."""

from datetime import datetime, timezone


def now() -> datetime:
    return datetime.now(timezone.utc)


def to_text(moment: datetime) -> str:
    """Fixed-width text, so that comparing two values as text compares the times."""
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def now_text() -> str:
    return to_text(now())
