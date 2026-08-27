from __future__ import annotations

from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field

from core.enums import Finishing, LeadPurpose, PropertyType


class DeliveryPreference(str, Enum):
    ANY = "any"
    READY = "ready"
    WITHIN_1Y = "within_1y"
    WITHIN_2Y = "within_2y"
    WITHIN_3Y = "within_3y"


class UserPreferences(BaseModel):
    """Lightweight preference profile (report §38). Shared by recommendations,
    conversation state, and lead qualification."""

    budget: Decimal | None = Field(default=None, ge=0, description="max total price, EGP")
    down_payment: Decimal | None = Field(default=None, ge=0, description="available, EGP")
    monthly_budget: Decimal | None = Field(default=None, ge=0, description="EGP / month")
    locations: list[str] = Field(default_factory=list, description="preferred city/area names")
    bedrooms: int | None = Field(default=None, ge=0, le=20)
    min_area: Decimal | None = Field(default=None, ge=0, description="m²")
    property_types: list[PropertyType] = Field(default_factory=list)
    purpose: LeadPurpose | None = None
    delivery_preference: DeliveryPreference = DeliveryPreference.ANY
    finishing: Finishing | None = None
    wants_3d: bool = False
