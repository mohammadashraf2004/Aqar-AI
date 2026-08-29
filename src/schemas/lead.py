from __future__ import annotations

import datetime as _dt
from decimal import Decimal

from pydantic import Field

from core.enums import LeadPurpose, LeadStatus, ViewingStatus
from core.money import piastres_to_egp
from schemas.common import ORMModel, StrictModel
from schemas.preferences import UserPreferences


class LeadCreate(StrictModel):
    preferences: UserPreferences = Field(default_factory=UserPreferences)
    selected_units: list[int] = Field(default_factory=list)
    selected_projects: list[int] = Field(default_factory=list)
    buying_timeline: str | None = Field(default=None, max_length=60)


class ViewingOut(ORMModel):
    id: int
    lead_id: int | None
    unit_id: int | None
    project_id: int | None
    requested_at: _dt.datetime
    preferred_slots: list
    status: ViewingStatus
    contact_name: str | None
    contact_phone: str | None


class LeadOut(ORMModel):
    id: int
    user_id: int | None
    developer_id: int | None
    budget_piastres: int | None
    down_payment_piastres: int | None
    monthly_budget_piastres: int | None
    preferred_locations: list
    property_type: str | None
    bedrooms: int | None
    purpose: LeadPurpose | None
    buying_timeline: str | None
    selected_units: list
    selected_projects: list
    lead_score: float
    status: LeadStatus
    notes: str | None
    created_at: _dt.datetime
    viewings: list[ViewingOut] = []

    @property
    def budget_egp(self) -> Decimal | None:
        return None if self.budget_piastres is None else piastres_to_egp(self.budget_piastres)


class ViewingCreate(StrictModel):
    unit_id: int | None = None
    project_id: int | None = None
    preferred_slots: list[str] = Field(default_factory=list, max_length=10)
    contact_name: str | None = Field(default=None, max_length=200)
    contact_phone: str | None = Field(default=None, max_length=32)


class LeadStatusUpdate(StrictModel):
    status: LeadStatus | None = None
    notes: str | None = Field(default=None, max_length=4000)
