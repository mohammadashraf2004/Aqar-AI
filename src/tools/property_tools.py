from __future__ import annotations

from core.money import piastres_to_egp
from repositories.developer_repository import DeveloperRepository
from repositories.project_repository import ProjectRepository
from repositories.unit_repository import UnitRepository
from schemas.recommendation import RecommendationRequest
from schemas.search import UnitSearchRequest
from services.property.service import PropertySearchService
from services.recommendation.service import RecommendationService
from tools.context import ToolContext


def _unit_brief(u, project=None) -> dict:
    proj = project or getattr(u, "project", None)
    viz = getattr(u, "visualization", None)
    return {
        "unit_id": u.id,
        "unit_number": u.unit_number,
        "project_id": u.project_id,
        "project_name": getattr(proj, "name", None),
        "city": getattr(proj, "city", None),
        "area": getattr(proj, "area", None),
        "property_type": u.property_type.value,
        "bedrooms": u.bedrooms,
        "bathrooms": u.bathrooms,
        "size_m2": float(u.area),
        "price_egp": float(piastres_to_egp(u.price_piastres)),
        "price_piastres": u.price_piastres,
        "status": u.status.value,
        "delivery_date": u.delivery_date.isoformat() if u.delivery_date else None,
        "has_3d": bool(viz and viz.has_3d),
    }


async def search_units(ctx: ToolContext, **filters) -> dict:
    from core.config import get_settings

    req = UnitSearchRequest(**{k: v for k, v in filters.items() if v is not None})
    res = await PropertySearchService(ctx.session).search_units(
        req, freshness_days=get_settings().INVENTORY_FRESHNESS_DAYS
    )
    return {
        "total": res.total,
        "returned": len(res.items),
        "units": [
            {
                **_unit_brief(_FakeUnitFromOut(i.unit), i.project),
                "availability": i.availability_label,
                "distance_km": i.distance_km,
                "relevance": i.relevance,
            }
            for i in res.items
        ],
    }


async def get_unit_details(ctx: ToolContext, unit_id: int) -> dict:
    u = await UnitRepository(ctx.session).get_full(unit_id)
    if u is None:
        return {"error": "unit not found", "unit_id": unit_id}
    brief = _unit_brief(u)
    brief["payment_plans"] = [
        {
            "name": p.name,
            "down_payment_egp": float(piastres_to_egp(p.down_payment_piastres))
            if p.down_payment_piastres else None,
            "installment_frequency": p.installment_frequency.value,
            "installment_months": p.installment_period_months,
            "installment_egp": float(piastres_to_egp(p.installment_piastres))
            if p.installment_piastres else None,
        }
        for p in u.payment_plans
    ]
    if u.visualization:
        brief["visualization"] = {
            "has_3d": u.visualization.has_3d,
            "model_format": u.visualization.model_format.value if u.visualization.model_format else None,
            "floor_plan_url": u.visualization.floor_plan_url,
            "virtual_tour_url": u.visualization.virtual_tour_url,
            "status": u.visualization.visualization_status.value,
        }
    return brief


async def get_project_details(ctx: ToolContext, project_id: int) -> dict:
    p = await ProjectRepository(ctx.session).get_full(project_id)
    if p is None:
        return {"error": "project not found", "project_id": project_id}
    return {
        "project_id": p.id,
        "name": p.name,
        "developer_id": p.developer_id,
        "developer_name": getattr(p.developer, "name", None),
        "city": p.city,
        "area": p.area,
        "status": p.status.value,
        "project_type": p.project_type.value if p.project_type else None,
        "delivery_date": p.delivery_date.isoformat() if p.delivery_date else None,
        "starting_price_egp": float(piastres_to_egp(p.starting_price_piastres))
        if p.starting_price_piastres else None,
        "amenities": p.amenities,
        "phases": [{"id": ph.id, "name": ph.name, "status": ph.status.value} for ph in p.phases],
    }


async def get_developer_details(ctx: ToolContext, developer_id: int) -> dict:
    d = await DeveloperRepository(ctx.session).get(developer_id)
    if d is None:
        return {"error": "developer not found", "developer_id": developer_id}
    return {
        "developer_id": d.id,
        "name": d.name,
        "description": d.description,
        "website": d.website,
        "reputation_score": float(d.reputation_score) if d.reputation_score is not None else None,
    }


async def get_available_units(ctx: ToolContext, **filters) -> dict:
    filters["statuses"] = ["available"]
    return await search_units(ctx, **filters)


async def compare_units(ctx: ToolContext, unit_ids: list[int]) -> dict:
    units = await UnitRepository(ctx.session).get_many_full(unit_ids)
    rows = [_unit_brief(u) for u in units]
    fields = ["price_egp", "size_m2", "bedrooms", "bathrooms", "delivery_date", "has_3d", "status"]
    return {
        "units": rows,
        "comparison": {f: {r["unit_number"]: r.get(f) for r in rows} for f in fields},
    }


async def compare_projects(ctx: ToolContext, project_ids: list[int]) -> dict:
    out = []
    for pid in project_ids:
        out.append(await get_project_details(ctx, pid))
    return {"projects": out}


async def recommend_units(
    ctx: ToolContext, preferences: dict, unit_ids: list[int] | None = None, limit: int = 10
) -> dict:
    req = RecommendationRequest(
        preferences=preferences, unit_ids=unit_ids, limit=limit
    )
    res = await RecommendationService(ctx.session).recommend(req)
    return {
        "total_considered": res.total_considered,
        "weights": res.weights,
        "recommendations": [
            {
                "unit_id": r.unit.id,
                "unit_number": r.unit.unit_number,
                "project_name": r.project.name,
                "price_egp": float(r.unit.price_egp),
                "score": r.score,
                "confidence": r.confidence,
                "reasons": r.reasons,
                "matched": r.matched_preferences,
                "mismatched": r.mismatched_preferences,
                "availability": r.availability_label,
            }
            for r in res.items
        ],
    }


class _FakeUnitFromOut:
    """Adapts a UnitOut back to the attribute shape ``_unit_brief`` expects."""

    def __init__(self, out) -> None:
        self.id = out.id
        self.unit_number = out.unit_number
        self.project_id = out.project_id
        self.property_type = out.property_type
        self.bedrooms = out.bedrooms
        self.bathrooms = out.bathrooms
        self.area = out.area
        self.price_piastres = out.price_piastres
        self.status = out.status
        self.delivery_date = out.delivery_date
        self.visualization = out.visualization
        self.project = None
