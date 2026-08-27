from __future__ import annotations

import re

from graph.state import GraphDeps
from tools import lead_tools

_VIEWING = re.compile(
    r"معاينة|زيارة|احجزلي|احجز لي|اطلبلي|book (?:a )?viewing|schedule .*viewing|request .*viewing",
    re.I,
)
_SAVE = re.compile(r"save (?:this|the) unit|احفظ|shortlist|أضف للمفضلة", re.I)


async def run(state: dict, deps: GraphDeps) -> dict:
    ctx = deps.tool_context()
    msg = state.get("message", "")
    prefs = state.get("preferences", {})
    units = state.get("selected_units", [])

    out: dict = {}

    # always (re)qualify the lead from the conversation so far
    lead = await lead_tools.create_lead(
        ctx, preferences=prefs, selected_units=units[:3] or None
    )
    out["lead"] = lead

    if _VIEWING.search(msg):
        unit_id = units[0] if units else None
        out["viewing"] = await lead_tools.request_viewing(ctx, unit_id=unit_id)
    if _SAVE.search(msg) and units:
        out["saved"] = await lead_tools.save_unit(ctx, unit_id=units[0])

    return {"lead_result": out}
