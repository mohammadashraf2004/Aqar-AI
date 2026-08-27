from __future__ import annotations

from dataclasses import asdict

from core.money import piastres_to_egp
from repositories.unit_repository import UnitRepository
from services.investment.service import (
    InvestmentService,
)
from services.investment.service import (
    calculate_investment_metrics as _metrics,
)
from services.investment.service import (
    compare_investment_options as _compare,
)
from tools.context import ToolContext


async def calculate_investment_metrics(ctx: ToolContext, unit_id: int) -> dict:
    u = await UnitRepository(ctx.session).get_full(unit_id)
    if u is None:
        return {"error": "unit not found", "unit_id": unit_id}
    m = _metrics(
        price_piastres=u.price_piastres,
        area_m2=float(u.area),
        annual_maintenance_piastres=(u.maintenance_fee_piastres or 0) * 12
        if u.maintenance_fee_piastres else 0,
        unit_id=u.id,
    )
    comps = await InvestmentService(ctx.session).market_comparables(u)
    d = asdict(m)
    d["price_per_m2_egp"] = float(piastres_to_egp(m.price_per_m2_piastres))
    d["estimated_annual_net_rent_egp"] = float(
        piastres_to_egp(m.estimated_annual_net_rent_piastres)
    )
    d["market_comparables"] = asdict(comps)
    d["disclaimer"] = "Rental yield and appreciation figures are ESTIMATES / ASSUMPTIONS, not guarantees."
    return d


async def compare_investment_options(ctx: ToolContext, unit_ids: list[int]) -> dict:
    units = await UnitRepository(ctx.session).get_many_full(unit_ids)
    metrics = [
        _metrics(price_piastres=u.price_piastres, area_m2=float(u.area), unit_id=u.id)
        for u in units
        if u.area
    ]
    return {"ranking": _compare(metrics), "disclaimer": "ESTIMATE-based ranking."}


async def get_market_comparables(ctx: ToolContext, unit_id: int) -> dict:
    u = await UnitRepository(ctx.session).get_full(unit_id)
    if u is None:
        return {"error": "unit not found", "unit_id": unit_id}
    return asdict(await InvestmentService(ctx.session).market_comparables(u))
