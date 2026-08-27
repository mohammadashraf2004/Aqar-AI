from __future__ import annotations

from graph.state import GraphDeps
from tools import investment_tools


async def run(state: dict, deps: GraphDeps) -> dict:
    ctx = deps.tool_context()
    unit_ids = state.get("selected_units", [])[:5]
    if not unit_ids:
        return {"investment_result": {"note": "no units in context to analyse"}}

    per_unit = []
    for uid in unit_ids:
        per_unit.append(await investment_tools.calculate_investment_metrics(ctx, uid))
    ranking = await investment_tools.compare_investment_options(ctx, unit_ids) if len(unit_ids) > 1 else None

    return {
        "investment_result": {
            "metrics": per_unit,
            "ranking": ranking,
            "disclaimer": "Investment figures are ESTIMATES / ASSUMPTIONS, not guarantees (spec §18).",
        }
    }
