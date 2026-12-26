"""Settings and business limits."""

import os
from datetime import timedelta

DEFAULT_DB_PATH = "booking.db"

MIN_LENGTH = timedelta(minutes=15)
MAX_LENGTH = timedelta(hours=8)
MAX_DAYS_AHEAD = 366
MAX_SERIES_WEEKS = 26

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200

KEY_CACHE_SECONDS = 600


def database_path() -> str:
    return os.environ.get("BOOKING_DB", DEFAULT_DB_PATH)
