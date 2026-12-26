"""Settings, read from environment variables when the app starts."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    db_path: str
    admin_key: str


def load_settings() -> Settings:
    admin_key = os.environ.get("VOUCHERS_ADMIN_KEY", "")
    if not admin_key:
        raise RuntimeError("VOUCHERS_ADMIN_KEY must be set")
    return Settings(os.environ.get("VOUCHERS_DB_PATH", "vouchers.db"), admin_key)
