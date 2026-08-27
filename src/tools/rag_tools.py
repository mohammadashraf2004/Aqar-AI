from __future__ import annotations

from schemas.knowledge import KnowledgeFilters
from tools.context import ToolContext


async def search_project_knowledge(
    ctx: ToolContext, query: str, filters: dict | None = None, top_k: int = 6
) -> dict:
    """Retrieve grounded context about projects / developers / policies.

    Returns ``has_support`` — when False the agent must NOT answer from
    general knowledge (spec §39).
    """
    if ctx.knowledge_service is None or ctx.kb_id is None:
        return {
            "has_support": False,
            "context": [],
            "citations": [],
            "note": "knowledge base not configured for this conversation",
        }
    f = KnowledgeFilters(**(filters or {}))
    res = await ctx.knowledge_service.retrieve(ctx.kb_id, query, filters=f, top_k=top_k)
    return {
        "query": query,
        "has_support": res.has_support,
        "context": [
            {"text": c.text, "score": c.score, "chunk_id": c.citation.chunk_id}
            for c in res.chunks
        ],
        "citations": [c.citation.model_dump() for c in res.chunks],
    }
