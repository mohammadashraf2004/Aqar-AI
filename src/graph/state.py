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
    ``config["configurable"]["deps"]``. Keeps nodes free of globals."""

    session: AsyncSession
    user_id: int | None = None
    kb_id: int | None = None
    knowledge_service: object | None = None
    llm: object | None = None  # generation client, optional

    def tool_context(self, kb_id: int | None = None):
        from tools.context import ToolContext

        return ToolContext(
            session=self.session,
            user_id=self.user_id,
            kb_id=kb_id if kb_id is not None else self.kb_id,
            knowledge_service=self.knowledge_service,
        )
