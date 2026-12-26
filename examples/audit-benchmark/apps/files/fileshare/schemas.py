"""Request bodies and shared parameter types."""

import unicodedata
from datetime import datetime
from typing import Annotated, Literal

from fastapi import Path
from pydantic import AfterValidator, BaseModel, Field, StringConstraints

Id = Annotated[int, Path(ge=1, le=2**63 - 1)]


def _check_email(value: str) -> str:
    local, _, domain = value.partition("@")
    if not local or "." not in domain or "@" in domain or " " in value:
        raise ValueError("not a valid email address")
    return value


def _check_file_name(value: str) -> str:
    if value in (".", "..") or "/" in value or "\\" in value:
        raise ValueError("a file name cannot be a path")
    if any(unicodedata.category(char) in ("Cc", "Cs") for char in value):
        raise ValueError("a file name cannot contain control characters")
    return value


Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, max_length=254),
    AfterValidator(_check_email),
]
Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
FileName = Annotated[Title, AfterValidator(_check_file_name)]


class Registration(BaseModel):
    email: Email
    password: str = Field(min_length=8, max_length=200)


class Login(BaseModel):
    email: Email
    password: str = Field(max_length=200)


class NewTeam(BaseModel):
    name: Title


class NewMember(BaseModel):
    email: Email
    role: Literal["viewer", "editor", "owner"] = "viewer"


class NewLink(BaseModel):
    expires_at: datetime | None = None
    # Sent back in a header, hence printable ASCII without spaces.
    password: str | None = Field(default=None, pattern=r"^[!-~]{4,200}$")
    max_downloads: int | None = Field(default=None, ge=1, le=1_000_000)
