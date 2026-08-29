from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, Query

from api.dependencies.auth import DbSession
from core.config import get_settings
from core.enums import PropertyType, UnitStatus
from core.ratelimit import rate_limit
from schemas.search import UnitSearchRequest, UnitSearchResponse, UnitSort
from services.property.service import PropertySearchService

router = APIRouter(
    tags=["search"],
    # Search runs geospatial and full-text queries; it is the cheapest way to
    # make the database work hard, so it gets its own tier (§21, §69).
    dependencies=[Depends(rate_limit("search", "RATE_LIMIT_SEARCH"))],
)


@router.post("/units/search", response_model=UnitSearchResponse)
async def search_units(req: UnitSearchRequest, session: DbSession) -> UnitSearchResponse:
    days = get_settings().INVENTORY_FRESHNESS_DAYS
    return await PropertySearchService(session).search_units(req, freshness_days=days)


@router.get("/units", response_model=UnitSearchResponse)
async def list_units(
    session: DbSession,
    q: str | None = Query(default=None, description="free-text keywords"),
    city: str | None = None,
    area: str | None = None,
    bedrooms: int | None = Query(default=None, ge=0, le=20),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    property_type: list[PropertyType] | None = Query(default=None),
    has_3d: bool | None = None,
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float | None = Query(default=None, gt=0, le=500),
    status: list[UnitStatus] | None = Query(default=None),
    sort: UnitSort | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> UnitSearchResponse:
    req = UnitSearchRequest(
        query=q,
        city=city,
        area=area,
        bedrooms=bedrooms,
        min_price=min_price,
        max_price=max_price,
        property_type=property_type,
        has_3d=has_3d,
        latitude=lat,
        longitude=lng,
        radius_km=radius_km,
        statuses=status or [UnitStatus.AVAILABLE],
        sort=sort,
        limit=limit,
        offset=offset,
    )
    days = get_settings().INVENTORY_FRESHNESS_DAYS
    return await PropertySearchService(session).search_units(req, freshness_days=days)
