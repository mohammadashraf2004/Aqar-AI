from __future__ import annotations

import datetime as _dt
from decimal import Decimal

from pydantic import Field, computed_field

from core.enums import (
    Finishing,
    ModelFormat,
    PropertyType,
    UnitStatus,
    VerificationSource,
    VisualizationStatus,
)
from core.money import piastres_to_egp
from schemas.common import ORMModel, StrictModel
from schemas.payment_plan import PaymentPlanOut


class UnitVisualizationOut(ORMModel):
    has_3d: bool
    model_format: ModelFormat | None
    # storage key of the 3D model file; not serialized — exposed via `model_url`
    object_key: str | None = Field(default=None, exclude=True)
    thumbnail_url: str | None
    floor_plan_url: str | None
    virtual_tour_url: str | None
    visualization_status: VisualizationStatus

    @computed_field
    @property
    def model_url(self) -> str | None:
        from storage.service import get_storage

        return get_storage().public_url(self.object_key) if self.object_key else None


class UnitBase(StrictModel):
    unit_number: str = Field(min_length=1, max_length=64)
    property_type: PropertyType
    area: Decimal = Field(gt=0)  # m²
    bedrooms: int | None = Field(default=None, ge=0, le=20)
    bathrooms: int | None = Field(default=None, ge=0, le=20)
    floor: int | None = Field(default=None, ge=-5, le=200)
    view: str | None = Field(default=None, max_length=120)
    finishing: Finishing | None = None
    price: Decimal = Field(gt=0)  # EGP
    currency: str = Field(default="EGP", min_length=3, max_length=3)
    maintenance_fee: Decimal | None = Field(default=None, ge=0)  # EGP
    status: UnitStatus = UnitStatus.AVAILABLE
    delivery_date: _dt.date | None = None
    phase_id: int | None = None


class UnitCreate(UnitBase):
    pass


class UnitUpdate(StrictModel):
    property_type: PropertyType | None = None
    area: Decimal | None = Field(default=None, gt=0)
    bedrooms: int | None = Field(default=None, ge=0, le=20)
    bathrooms: int | None = Field(default=None, ge=0, le=20)
    floor: int | None = None
    view: str | None = None
    finishing: Finishing | None = None
    price: Decimal | None = Field(default=None, gt=0)
    maintenance_fee: Decimal | None = Field(default=None, ge=0)
    status: UnitStatus | None = None
    delivery_date: _dt.date | None = None
    phase_id: int | None = None


class UnitOut(ORMModel):
    id: int
    project_id: int
    phase_id: int | None
    unit_number: str
    property_type: PropertyType
    area: Decimal
    bedrooms: int | None
    bathrooms: int | None
    floor: int | None
    view: str | None
    finishing: Finishing | None
    price_piastres: int
    currency: str
    maintenance_fee_piastres: int | None
    images: list[str] = []
    status: UnitStatus
    delivery_date: _dt.date | None
    last_verified_at: _dt.datetime | None
    price_verified_at: _dt.datetime | None
    availability_verified_at: _dt.datetime | None
    verification_source: VerificationSource | None
    visualization: UnitVisualizationOut | None = None

    @computed_field
    @property
    def price_egp(self) -> Decimal:
        return piastres_to_egp(self.price_piastres)

    @computed_field
    @property
    def image_urls(self) -> list[str]:
        from storage.service import get_storage

        s = get_storage()
        return [s.public_url(k) for k in self.images]

    @computed_field
    @property
    def has_3d(self) -> bool:
        return bool(self.visualization and self.visualization.has_3d)


class UnitDetailOut(UnitOut):
    """Full unit payload for the details screen — includes payment plans."""

    payment_plans: list[PaymentPlanOut] = []
