from __future__ import annotations

import datetime as _dt
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field, model_validator

from core.enums import Finishing, PropertyType, UnitStatus
from schemas.common import ORMModel, StrictModel
from schemas.unit import UnitOut


class UnitSort(str, Enum):
    RELEVANCE = "relevance"
    PRICE_ASC = "price_asc"
    PRICE_DESC = "price_desc"
    AREA_ASC = "area_asc"
    AREA_DESC = "area_desc"
    DELIVERY_SOONEST = "delivery_soonest"
    NEWEST = "newest"
    DISTANCE = "distance"


class UnitSearchRequest(StrictModel):
    query: str | None = Field(default=None, description="free-text keywords (Arabic/English)")

    city: str | None = None
    area: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    radius_km: float | None = Field(default=None, gt=0, le=500)

    property_type: list[PropertyType] | None = None
    bedrooms: int | None = Field(default=None, ge=0, le=20)
    bedrooms_min: int | None = Field(default=None, ge=0, le=20)
    bedrooms_max: int | None = Field(default=None, ge=0, le=20)
    bathrooms_min: int | None = Field(default=None, ge=0, le=20)

    min_price: Decimal | None = Field(default=None, ge=0)  # EGP
    max_price: Decimal | None = Field(default=None, ge=0)  # EGP
    min_area: Decimal | None = Field(default=None, ge=0)   # m²
    max_area: Decimal | None = Field(default=None, ge=0)   # m²

    finishing: list[Finishing] | None = None
    has_3d: bool | None = None
    delivery_before: _dt.date | None = None

    developer_id: int | None = None
    project_id: int | None = None
    statuses: list[UnitStatus] = Field(default_factory=lambda: [UnitStatus.AVAILABLE])
    # NB: there is deliberately no "include hidden units" field here. Anything
    # declared on a request model is something a client can send; the flag is a
    # keyword argument to ``PropertySearchService.search_units`` instead, so
    # only a caller that has already established ownership can pass it (§13).

    sort: UnitSort | None = None
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _check(self):
        if (self.latitude is None) ^ (self.longitude is None):
            raise ValueError("latitude and longitude must be given together")
        if self.radius_km is not None and self.latitude is None:
            raise ValueError("radius_km requires latitude/longitude")
        if self.sort == UnitSort.DISTANCE and self.latitude is None:
            raise ValueError("sort=distance requires latitude/longitude")
        return self

    def effective_sort(self) -> UnitSort:
        if self.sort:
            return self.sort
        if self.query:
            return UnitSort.RELEVANCE
        if self.latitude is not None:
            return UnitSort.DISTANCE
        return UnitSort.NEWEST


class ProjectSummary(ORMModel):
    id: int
    name: str
    developer_id: int
    city: str | None
    area: str | None


class UnitSearchItem(BaseModel):
    unit: UnitOut
    project: ProjectSummary
    distance_km: float | None = None
    relevance: float | None = None
    availability_label: str


class UnitSearchResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[UnitSearchItem]
