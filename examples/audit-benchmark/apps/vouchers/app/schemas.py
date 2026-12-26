"""Request bodies and their limits."""

from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints
from pydantic import field_validator

from app import clock

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NewShop(Body):
    name: Name


class WithExpiry(Body):
    expires_at: AwareDatetime | None = None

    @field_validator("expires_at")
    @classmethod
    def in_the_future(cls, value):
        if value is not None and value <= clock.now():
            raise ValueError("must be in the future")
        return value


class NewGiftCards(WithExpiry):
    amount_cents: int = Field(strict=True, ge=1, le=1_000_000)
    count: int = Field(default=1, strict=True, ge=1, le=500)


class NewVoucher(WithExpiry):
    percent: int = Field(strict=True, ge=1, le=100)
    max_uses: int = Field(default=1, strict=True, ge=1, le=1_000_000)


class Redeem(Body):
    order_ref: Name
    order_total_cents: int = Field(strict=True, ge=1, le=100_000_000)


class Refund(Body):
    amount_cents: int | None = Field(default=None, strict=True, ge=1, le=100_000_000)
