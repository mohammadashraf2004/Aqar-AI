"""Runs the LangGraph and persists the shared text/voice conversation state
(spec §34). One ``conversations`` row per ``session_id``; the Gemini Live
session (Phase 9) reads and writes the same row.
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.enums import ConversationChannel, Language
from graph.real_estate_graph import get_graph
from graph.state import GraphDeps
from models.db_schemes.conversation import Conversation


class ChatResult:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class ConversationService:
    def __init__(self, session: AsyncSession, *, app=None) -> None:
        self.session = session
        self.app = app

    async def _load(self, session_id: str, user_id: int | None, channel: ConversationChannel) -> Conversation:
        conv = (
            await self.session.execute(
                select(Conversation).where(Conversation.session_id == session_id)
            )
        ).scalar_one_or_none()
        if conv is None:
            conv = Conversation(session_id=session_id, user_id=user_id, channel=channel)
            self.session.add(conv)
            await self.session.flush()
        elif user_id and conv.user_id is None:
            conv.user_id = user_id
        return conv

    def _deps(self, user_id: int | None, kb_id: int | None) -> GraphDeps:
        knowledge_service = None
        llm = None
        if self.app is not None and hasattr(self.app, "embedding_client") and hasattr(
            self.app, "vectordb_client"
        ):
            from services.knowledge.service import KnowledgeRetrievalService

            knowledge_service = KnowledgeRetrievalService.from_app(self.app, self.session)
        if self.app is not None and hasattr(self.app, "generation_client"):
            llm = self.app.generation_client
        return GraphDeps(
            session=self.session,
            user_id=user_id,
            kb_id=kb_id,
            knowledge_service=knowledge_service,
            llm=llm,
        )

    async def chat(
        self,
        *,
        message: str,
        session_id: str | None = None,
        user_id: int | None = None,
        language: str | None = None,
        channel: ConversationChannel = ConversationChannel.TEXT,
    ) -> ChatResult:
        session_id = session_id or f"sess_{uuid.uuid4().hex[:16]}"
        conv = await self._load(session_id, user_id, channel)
        kb_id = (conv.state or {}).get("kb_id")

        state_in = {
            "session_id": session_id,
            "user_id": user_id,
            "language": language or (conv.language.value if conv.language else "ar"),
            "message": message,
            "preferences": (conv.state or {}).get("preferences", {}),
        }
        from core.observability import CHAT_TURNS

        CHAT_TURNS.labels(channel=channel.value).inc()
        graph = get_graph()
        result = await graph.ainvoke(
            state_in, config={"configurable": {"deps": self._deps(user_id, kb_id)}}
        )

        # persist shared state
        new_state = dict(conv.state or {})
        new_state["preferences"] = result.get("preferences", {})
        if result.get("selected_units"):
            new_state["selected_units"] = result["selected_units"]
        conv.state = new_state
        conv.transcript = (conv.transcript or []) + [
            {"role": "user", "text": message},
            {"role": "assistant", "text": result.get("response", "")},
        ]
        if language:
            conv.language = Language(language) if language in ("ar", "en") else conv.language
        await self.session.commit()

        return ChatResult(
            session_id=session_id,
            response=result.get("response", ""),
            route=result.get("route", []),
            preferences=result.get("preferences", {}),
            property_result=result.get("property_result"),
            investment_result=result.get("investment_result"),
            knowledge_result=result.get("knowledge_result"),
            lead_result=result.get("lead_result"),
            citations=result.get("citations", []),
            selected_units=result.get("selected_units", []),
        )
