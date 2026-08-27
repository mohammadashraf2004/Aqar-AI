from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession


@dataclass
class ToolContext:
    """Everything a tool needs. Agents get one of these; tools never open their
    own sessions or reach for globals."""

    session: AsyncSession
    user_id: int | None = None
    kb_id: int | None = None
    knowledge_service: object | None = None  # KnowledgeRetrievalService | None
