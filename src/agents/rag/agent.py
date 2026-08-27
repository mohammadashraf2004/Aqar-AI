from __future__ import annotations

from graph.state import GraphDeps
from tools import rag_tools


async def run(state: dict, deps: GraphDeps) -> dict:
    ctx = deps.tool_context()
    query = state.get("message", "")

    # scope to a project if the property agent surfaced one
    filters: dict = {}
    prop = state.get("property_result") or {}
    units = (prop.get("search") or {}).get("units") or []
    if units and units[0].get("project_id"):
        filters["project_id"] = units[0]["project_id"]

    result = await rag_tools.search_project_knowledge(ctx, query=query, filters=filters or None)
    return {
        "knowledge_result": result,
        "citations": result.get("citations", []),
    }
