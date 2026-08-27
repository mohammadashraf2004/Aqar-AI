from __future__ import annotations

from graph.state import GraphDeps
from tools import property_tools
from tools.context import ToolContext


def _search_kwargs(prefs: dict) -> dict:
    kw: dict = {}
    if prefs.get("budget") is not None:
        kw["max_price"] = prefs["budget"]
    if prefs.get("bedrooms") is not None:
        kw["bedrooms"] = prefs["bedrooms"]
    if prefs.get("min_area") is not None:
        kw["min_area"] = prefs["min_area"]
    if prefs.get("property_types"):
        kw["property_type"] = list(prefs["property_types"])
    if prefs.get("wants_3d"):
        kw["has_3d"] = True
    locs = prefs.get("locations") or []
    if locs:
        kw["city"] = locs[0]
    kw["limit"] = 20
    return kw


async def run(state: dict, deps: GraphDeps) -> dict:
    prefs = state.get("preferences", {})
    ctx: ToolContext = deps.tool_context()

    kw = _search_kwargs(prefs)
    result = await property_tools.search_units(ctx, **kw)

    # if a location was given but the city filter found nothing, retry without it
    if result["total"] == 0 and "city" in kw:
        kw.pop("city")
        result = await property_tools.search_units(ctx, **kw)

    unit_ids = [u["unit_id"] for u in result.get("units", [])]
    reco = None
    if unit_ids:
        reco = await property_tools.recommend_units(
            ctx, preferences=prefs, unit_ids=unit_ids, limit=min(10, len(unit_ids))
        )

    return {
        "property_result": {"search": result, "recommendation": reco},
        "selected_units": unit_ids[:10],
    }
