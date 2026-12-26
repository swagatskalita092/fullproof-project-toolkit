"""Settings, read from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_path: Path
    storage_path: Path
    max_upload_bytes: int = 100 * 1024 * 1024
    team_quota_bytes: int = 1024 * 1024 * 1024

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        return cls(
            database_path=Path(env.get("FILESHARE_DB", "data/fileshare.db")),
            storage_path=Path(env.get("FILESHARE_STORAGE", "data/blobs")),
            max_upload_bytes=int(env.get("FILESHARE_MAX_UPLOAD_BYTES", cls.max_upload_bytes)),
            team_quota_bytes=int(env.get("FILESHARE_TEAM_QUOTA_BYTES", cls.team_quota_bytes)),
        )
