"""Billing inputs. Monetary values are integer Tunisian millimes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Text = Annotated[str, Field(min_length=1, max_length=200)]
Slug = Annotated[str, Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=80)]


class BillingInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PlanInput(BillingInput):
    name: Text
    slug: Slug
    description: str = Field(default="", max_length=2000)
    price_millimes: int = Field(ge=0, le=100_000_000, strict=True)
    currency: Literal["TND"] = "TND"
    duration_days: int = Field(default=30, ge=1, le=3660, strict=True)
    features: list[Text] = Field(default_factory=list, max_length=50)
    active: bool = False
    display_order: int = Field(default=0, ge=0, le=10000)
    badge: str = Field(default="", max_length=60)
    discount_percent: int = Field(default=0, ge=0, le=99, strict=True)

    @model_validator(mode="after")
    def free_plan(self):
        if self.slug == "free" and (self.price_millimes or self.discount_percent):
            raise ValueError("Le plan Free doit rester gratuit.")
        if self.slug != "free" and self.price_millimes == 0:
            raise ValueError("Un pack payant doit avoir un prix positif.")
        return self


class PromotionInput(BillingInput):
    code: str = Field(pattern=r"^[A-Z0-9_-]{3,40}$")
    active: bool = True
    kind: Literal["percent", "fixed"] = "percent"
    value: int = Field(ge=1, le=100_000_000, strict=True)
    starts_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    max_uses: Optional[int] = Field(default=None, ge=1, le=10000, strict=True)
    plan_ids: list[UUID] = Field(default_factory=list, max_length=100)

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("starts_at", "expires_at")
    @classmethod
    def utc_date(cls, value):
        if value is not None:
            if value.tzinfo is None:
                raise ValueError("Le fuseau horaire est obligatoire.")
            return value.astimezone(timezone.utc)
        return value

    @model_validator(mode="after")
    def valid_discount(self):
        if self.kind == "percent" and self.value > 99:
            raise ValueError("La remise doit être comprise entre 1 et 99 %.")
        if self.starts_at and self.expires_at and self.expires_at <= self.starts_at:
            raise ValueError("L'expiration doit suivre la date de début.")
        return self


class QuoteInput(BillingInput):
    plan_id: UUID
    promo_code: str = Field(default="", max_length=40)


class CheckoutInput(QuoteInput):
    idempotency_key: UUID


class RecoveryInput(BillingInput):
    payment_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,200}$")
