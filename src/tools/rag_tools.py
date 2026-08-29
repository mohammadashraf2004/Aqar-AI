from __future__ import annotations

from schemas.knowledge import KnowledgeFilters, RetrievalScope
from tools.context import ToolContext


async def search_project_knowledge(
    ctx: ToolContext, query: str, filters: dict | None = None, top_k: int = 6
) -> dict:
    """Retrieve grounded context about projects / developers / policies.

    Returns ``has_support`` — when False the agent must NOT answer from
    general knowledge (spec §39).

    The retrieval scope comes from ``ctx.principal``, i.e. from the
    authenticated caller, never from ``filters`` (security spec §28–29). A
    model asking for another developer's documents therefore retrieves nothing
    rather than being refused — there is no oracle to probe.
    """
    if ctx.knowledge_service is None or ctx.kb_id is None:
        return {
            "has_support": False,
            "context": [],
            "citations": [],
            "note": "knowledge base not configured for this conversation",
        }
    try:
        f = KnowledgeFilters(**(filters or {}))
    except ValueError as exc:  # unknown/invalid filter key from the model
        return {"has_support": False, "context": [], "citations": [], "note": str(exc)[:200]}

    res = await ctx.knowledge_service.retrieve(
        ctx.kb_id,
        query,
        scope=RetrievalScope.for_principal(ctx.principal),
        filters=f,
        top_k=top_k,
    )
    return {
        "query": query,
        "has_support": res.has_support,
        "context": [
            {"text": c.text, "score": c.score, "chunk_id": c.citation.chunk_id}
            for c in res.chunks
        ],
        "citations": [c.citation.model_dump() for c in res.chunks],
    }
