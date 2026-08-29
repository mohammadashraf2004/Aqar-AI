from __future__ import annotations

import datetime as _dt
from decimal import Decimal

from pydantic import Field, computed_field

from core.enums import PhaseStatus, ProjectStatus, PropertyType
from core.money import piastres_to_egp
from schemas.common import ORMModel, StrictModel


class PhaseCreate(StrictModel):
    name: str = Field(min_length=1, max_length=160)
    description: str | None = None
    status: PhaseStatus = PhaseStatus.PLANNING
    delivery_date: _dt.date | None = None


class PhaseOut(ORMModel):
    id: int
    project_id: int
    name: str
    description: str | None
    status: PhaseStatus
    delivery_date: _dt.date | None


class ProjectCreate(StrictModel):
    name: str = Field(min_length=2, max_length=255)
    description: str | None = None
    city: str | None = Field(default=None, max_length=120)
    area: str | None = Field(default=None, max_length=160)
    address: str | None = Field(default=None, max_length=512)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    project_type: PropertyType | None = None
    status: ProjectStatus = ProjectStatus.UNDER_CONSTRUCTION
    delivery_date: _dt.date | None = None
    starting_price: Decimal | None = Field(default=None, ge=0)  # EGP
    amenities: list[str] = Field(default_factory=list)


class ProjectUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = None
    city: str | None = None
    area: str | None = None
    address: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    project_type: PropertyType | None = None
    status: ProjectStatus | None = None
    delivery_date: _dt.date | None = None
    starting_price: Decimal | None = Field(default=None, ge=0)
    amenities: list[str] | None = None


class ProjectOut(ORMModel):
    id: int
    developer_id: int
    name: str
    description: str | None
    city: str | None
    area: str | None
    address: str | None
    latitude: float | None
    longitude: float | None
    project_type: PropertyType | None
    status: ProjectStatus
    delivery_date: _dt.date | None
    starting_price_piastres: int | None
    amenities: list[str]
    images: list[str] = []
    phases: list[PhaseOut] = []

    @computed_field
    @property
    def starting_price_egp(self) -> Decimal | None:
        return None if self.starting_price_piastres is None else piastres_to_egp(self.starting_price_piastres)

    @computed_field
    @property
    def image_urls(self) -> list[str]:
        from storage.service import get_storage

        s = get_storage()
        return [s.public_url(k) for k in self.images]
