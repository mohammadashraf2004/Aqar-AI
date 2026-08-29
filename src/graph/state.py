from __future__ import annotations

from dataclasses import dataclass
from typing import Any, TypedDict

from sqlalchemy.ext.asyncio import AsyncSession


class ConversationState(TypedDict, total=False):
    session_id: str
    user_id: int | None
    language: str
    message: str

    preferences: dict[str, Any]
    route: list[str]

    property_result: dict[str, Any]
    investment_result: dict[str, Any]
    knowledge_result: dict[str, Any]
    lead_result: dict[str, Any]

    selected_units: list[int]
    citations: list[dict[str, Any]]
    response: str


@dataclass
class GraphDeps:
    """Per-request dependencies handed to graph nodes via
    ``config["configurable"]["deps"]``. Keeps nodes free of globals.

    ``principal`` is the authenticated identity the whole turn runs under. It is
    built once, from the request's bearer token, and every tool context derived
    from these deps inherits it — so no graph node can widen its own authority
    (security spec §24–25, §77).

    ``budget`` is shared across all nodes of a turn so the §22 tool-call ceiling
    applies to the turn as a whole, not per agent.
    """

    session: AsyncSession
    user_id: int | None = None
    kb_id: int | None = None
    knowledge_service: object | None = None
    llm: object | None = None  # generation client, optional
    principal: object | None = None  # tools.context.Principal
    budget: object | None = None  # tools.context.ToolBudget

    def tool_context(self, kb_id: int | None = None):
        from tools.context import Principal, ToolBudget, ToolContext

        if self.budget is None:
            self.budget = ToolBudget()
        return ToolContext(
            session=self.session,
            user_id=self.user_id,
            kb_id=kb_id if kb_id is not None else self.kb_id,
            knowledge_service=self.knowledge_service,
            principal=self.principal or Principal(user_id=self.user_id),
            budget=self.budget,
        )
