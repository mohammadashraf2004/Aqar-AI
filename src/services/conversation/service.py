"""Runs the LangGraph and persists the shared text/voice conversation state
(spec §34). One ``conversations`` row per ``session_id``; the Gemini Live
session (Phase 9) reads and writes the same row.
"""
from __future__ import annotations

import asyncio
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.ai_guardrails import clamp_user_message, screen_response
from core.config import get_settings
from core.enums import ConversationChannel, Language
from graph.real_estate_graph import get_graph
from graph.state import GraphDeps
from models.db_schemes.conversation import Conversation
from tools.context import Principal, ToolBudget


class ConversationAccessError(Exception):
    """A session id that belongs to somebody else (security spec §80)."""

    def __init__(self, message: str = "conversation not found", *, status_code: int = 404) -> None:
        super().__init__(message)
        self.status_code = status_code


class ChatResult:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class ConversationService:
    def __init__(self, session: AsyncSession, *, app=None) -> None:
        self.session = session
        self.app = app

    async def _load(self, session_id: str, user_id: int | None, channel: ConversationChannel) -> Conversation:
        """Load or create the conversation, enforcing ownership (§80).

        Session ids are guessable-ish strings, so possession of one is not
        authorization. An owned conversation is reachable only by its owner;
        an anonymous one can be adopted by the first signed-in caller and is
        then closed to everyone else. 404 rather than 403 so the endpoint
        cannot be used to probe which session ids exist (§14).
        """
        conv = (
            await self.session.execute(
                select(Conversation).where(Conversation.session_id == session_id)
            )
        ).scalar_one_or_none()
        if conv is None:
            conv = Conversation(session_id=session_id, user_id=user_id, channel=channel)
            self.session.add(conv)
            await self.session.flush()
            return conv
        if conv.user_id is not None and conv.user_id != user_id:
            raise ConversationAccessError()
        if user_id and conv.user_id is None:
            conv.user_id = user_id
        return conv

    def _deps(
        self, user_id: int | None, kb_id: int | None, principal: Principal | None = None
    ) -> GraphDeps:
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
            principal=principal or Principal(user_id=user_id),
            budget=ToolBudget(),
        )

    async def chat(
        self,
        *,
        message: str,
        session_id: str | None = None,
        user_id: int | None = None,
        language: str | None = None,
        channel: ConversationChannel = ConversationChannel.TEXT,
        principal: Principal | None = None,
    ) -> ChatResult:
        s = get_settings()
        clamp_user_message(message)  # §22 prompt-size ceiling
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
        # §23: a hard step ceiling and a wall-clock timeout, so a graph that
        # loops or an upstream model that hangs terminates on our terms.
        try:
            result = await asyncio.wait_for(
                graph.ainvoke(
                    state_in,
                    config={
                        "configurable": {"deps": self._deps(user_id, kb_id, principal)},
                        "recursion_limit": s.AI_MAX_GRAPH_STEPS,
                    },
                ),
                timeout=s.AI_TURN_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError as exc:
            from core.logging import get_logger

            get_logger("chat").warning("chat.turn_timeout", session_id=session_id)
            raise ConversationAccessError(
                "the assistant took too long to respond — please try again",
                status_code=504,
            ) from exc

        # §76: screen the assistant's text before it is persisted or returned.
        screened = screen_response(
            result.get("response", ""), language=state_in["language"]
        )
        result["response"] = screened.text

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
