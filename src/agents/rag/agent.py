from __future__ import annotations

from graph.state import GraphDeps
from repositories.knowledge_base_repository import KnowledgeBaseRepository
from tools import rag_tools


async def run(state: dict, deps: GraphDeps) -> dict:
    query = state.get("message", "")

    # scope to a project the property agent surfaced, and resolve its KB
    filters: dict = {}
    kb_id = deps.kb_id
    prop = state.get("property_result") or {}
    units = (prop.get("search") or {}).get("units") or []
    project_id = units[0].get("project_id") if units else None
    if project_id:
        filters["project_id"] = project_id
        if kb_id is None:
            kb = await KnowledgeBaseRepository(deps.session).for_project(project_id)
            kb_id = kb.id if kb else None

    ctx = deps.tool_context(kb_id=kb_id)
    result = await rag_tools.search_project_knowledge(ctx, query=query, filters=filters or None)
    return {"knowledge_result": result, "citations": result.get("citations", [])}
