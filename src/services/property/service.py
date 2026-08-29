"""Structured property search — Postgres filters + PostGIS radius + FTS.

Deterministic and tool-callable. The LLM turns natural language into a
``UnitSearchRequest``; this service executes it. Availability freshness is
reported per result (report §40), never silently hidden.
"""
from __future__ import annotations

from geoalchemy2 import Geography
from sqlalchemy import Float, and_, cast, func, literal, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from core.enums import UnitStatus
from core.money import egp_to_piastres
from models.db_schemes.project import Project
from models.db_schemes.unit import Unit, UnitVisualization
from schemas.search import (
    ProjectSummary,
    UnitOut,
    UnitSearchItem,
    UnitSearchRequest,
    UnitSearchResponse,
    UnitSort,
)
from services.inventory.service import availability_label

_TSCONFIG = "simple"


class PropertySearchService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def search_units(
        self,
        req: UnitSearchRequest,
        *,
        freshness_days: int,
        include_hidden: bool = False,
    ) -> UnitSearchResponse:
        """Execute a structured search.

        ``include_hidden`` is a keyword argument rather than a request field on
        purpose: it must be unreachable from a request body, so only a caller
        that has already established ownership can pass it (§13).
        """
        # A client chooses which statuses to see, but never gets to choose
        # HIDDEN: that is the developer saying "do not show this", and asking
        # for it politely does not change the answer (§13, §66). Owning
        # developers read their hidden inventory through the tenant-scoped
        # /developer routes instead.
        statuses = list(req.statuses or UnitStatus.publicly_visible())
        if not include_hidden:
            statuses = [s for s in statuses if s != UnitStatus.HIDDEN]
        if not statuses:
            return UnitSearchResponse(total=0, limit=req.limit, offset=req.offset, items=[])
        conds = [Unit.status.in_(statuses)]

        if req.developer_id is not None:
            conds.append(Project.developer_id == req.developer_id)
        if req.project_id is not None:
            conds.append(Unit.project_id == req.project_id)
        if req.city:
            conds.append(Project.city.ilike(req.city))
        if req.area:
            conds.append(Project.area.ilike(f"%{req.area}%"))
        if req.property_type:
            conds.append(Unit.property_type.in_(req.property_type))
        if req.finishing:
            conds.append(Unit.finishing.in_(req.finishing))
        if req.bedrooms is not None:
            conds.append(Unit.bedrooms == req.bedrooms)
        if req.bedrooms_min is not None:
            conds.append(Unit.bedrooms >= req.bedrooms_min)
        if req.bedrooms_max is not None:
            conds.append(Unit.bedrooms <= req.bedrooms_max)
        if req.bathrooms_min is not None:
            conds.append(Unit.bathrooms >= req.bathrooms_min)
        if req.min_price is not None:
            conds.append(Unit.price_piastres >= egp_to_piastres(req.min_price))
        if req.max_price is not None:
            conds.append(Unit.price_piastres <= egp_to_piastres(req.max_price))
        if req.min_area is not None:
            conds.append(Unit.area >= req.min_area)
        if req.max_area is not None:
            conds.append(Unit.area <= req.max_area)
        if req.delivery_before is not None:
            conds.append(Unit.delivery_date <= req.delivery_before)
        if req.has_3d is True:
            conds.append(
                Unit.visualization.has(
                    and_(UnitVisualization.has_3d.is_(True))
                )
            )
        elif req.has_3d is False:
            conds.append(~Unit.visualization.has(UnitVisualization.has_3d.is_(True)))

        # ── free-text (FTS over unit + project vectors) ──
        rank_col = literal(None)
        if req.query:
            tsq = func.websearch_to_tsquery(_TSCONFIG, req.query)
            conds.append(
                or_(
                    Unit.search_vector.op("@@")(tsq),
                    Project.search_vector.op("@@")(tsq),
                )
            )
            rank_col = (
                func.coalesce(func.ts_rank(Unit.search_vector, tsq), 0.0)
                + func.coalesce(func.ts_rank(Project.search_vector, tsq), 0.0)
            )

        # ── PostGIS radius ──
        distance_col = literal(None)
        if req.latitude is not None:
            point = cast(
                func.ST_SetSRID(
                    func.ST_MakePoint(literal(req.longitude), literal(req.latitude)), 4326
                ),
                Geography,
            )
            distance_col = func.ST_Distance(Project.location, point)
            radius_m = (req.radius_km or 10.0) * 1000.0
            conds.append(Project.location.isnot(None))
            conds.append(func.ST_DWithin(Project.location, point, radius_m))

        base = select(Unit, Project).join(Project, Unit.project_id == Project.id).where(*conds)

        total = int(
            (
                await self.session.execute(
                    select(func.count()).select_from(base.subquery())
                )
            ).scalar_one()
        )

        stmt = (
            select(
                Unit,
                Project,
                cast(distance_col, Float).label("distance_m"),
                cast(rank_col, Float).label("relevance"),
            )
            .join(Project, Unit.project_id == Project.id)
            .where(*conds)
            .options(selectinload(Unit.visualization))
        )
        stmt = self._order(stmt, req.effective_sort()).limit(req.limit).offset(req.offset)

        rows = (await self.session.execute(stmt)).all()
        items = [
            UnitSearchItem(
                unit=UnitOut.model_validate(u),
                project=ProjectSummary.model_validate(p),
                distance_km=None if dist is None else round(dist / 1000.0, 3),
                relevance=None if rank is None else float(rank),
                availability_label=availability_label(u, days=freshness_days),
            )
            for (u, p, dist, rank) in rows
        ]
        return UnitSearchResponse(total=total, limit=req.limit, offset=req.offset, items=items)

    @staticmethod
    def _order(stmt, sort: UnitSort):
        if sort == UnitSort.RELEVANCE:
            return stmt.order_by(text("relevance DESC NULLS LAST"), Unit.price_piastres.asc())
        if sort == UnitSort.DISTANCE:
            return stmt.order_by(text("distance_m ASC NULLS LAST"), Unit.price_piastres.asc())
        return stmt.order_by(
            {
                UnitSort.PRICE_ASC: Unit.price_piastres.asc(),
                UnitSort.PRICE_DESC: Unit.price_piastres.desc(),
                UnitSort.AREA_ASC: Unit.area.asc(),
                UnitSort.AREA_DESC: Unit.area.desc(),
                UnitSort.DELIVERY_SOONEST: Unit.delivery_date.asc().nullslast(),
                UnitSort.NEWEST: Unit.created_at.desc(),
            }[sort]
        )
