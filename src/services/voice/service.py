"""Gemini Live orchestration (spec §24–34).

Voice and text share EVERYTHING below the transport: the same
``tools.registry``, services, repositories, database, RAG, recommendation,
finance and lead logic, and the same ``conversations`` row for state.
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.enums import ConversationChannel
from models.db_schemes.conversation import Conversation
from stores.llm.templates.template_parser import TemplateParser
from tools.context import ToolContext
from tools.registry import call_tool, gemini_declarations
from voice.gemini_live import EphemeralToken, live_session_config, mint_ephemeral_token


class GeminiLiveService:
    def __init__(self, session: AsyncSession, *, app=None) -> None:
        self.session = session
        self.app = app

    # ── system prompt ───────────────────────────────────────────
    def system_instruction(self, language: str = "ar") -> str:
        # pick the template locale by the requested language, not the app default
        tp = TemplateParser(
            language=language if language in ("ar", "en") else get_settings().PRIMARY_LANG,
            default_language=get_settings().DEFAULT_LANG,
        )
        text = tp.get("voice", "system_prompt", {"language": language})
        return text or "You are a professional Egyptian real-estate voice consultant."

    # ── token minting ───────────────────────────────────────────
    async def create_session_token(
        self, *, user_id: int, session_id: str | None, language: str = "ar"
    ) -> dict:
        session_id = session_id or f"sess_{uuid.uuid4().hex[:16]}"
        await self._ensure_conversation(session_id, user_id)

        tok: EphemeralToken = mint_ephemeral_token(session_id=session_id)
        cfg = live_session_config(
            system_instruction=self.system_instruction(language),
            tool_declarations=gemini_declarations(),
        )
        from core.observability import VOICE_TOKENS
        VOICE_TOKENS.inc()
        s = get_settings()
        return {
            "token": tok.token,
            "expires_at": tok.expires_at,
            "session_id": session_id,
            "model": s.GEMINI_LIVE_MODEL,
            "voice": s.GEMINI_LIVE_VOICE,
            "input_sample_rate": s.GEMINI_LIVE_INPUT_SAMPLE_RATE,
            "output_sample_rate": s.GEMINI_LIVE_OUTPUT_SAMPLE_RATE,
            "config": cfg,
        }

    # ── tool bridge (spec §28) ──────────────────────────────────
    async def execute_tool(
        self, *, user_id: int | None, session_id: str, name: str, args: dict
    ) -> dict:
        conv = await self._get_conversation(session_id)
        kb_id = (conv.state or {}).get("kb_id") if conv else None
        ctx = ToolContext(
            session=self.session,
            user_id=user_id,
            kb_id=kb_id,
            knowledge_service=self._knowledge_service(),
        )
        result = await call_tool(name, ctx, **(args or {}))

        # keep the shared preference profile in sync when the model asserts one
        if conv is not None and name in ("recommend_units", "create_lead") and "preferences" in (args or {}):
            state = dict(conv.state or {})
            state["preferences"] = {**state.get("preferences", {}), **args["preferences"]}
            conv.state = state
        await self.session.commit()
        return result

    # ── transcript persistence (spec §31) ──────────────────────
    async def append_transcript(
        self, *, session_id: str, user_id: int | None, role: str, text: str
    ) -> None:
        if not get_settings().VOICE_STORE_TRANSCRIPTS:
            return
        conv = await self._ensure_conversation(session_id, user_id, ConversationChannel.VOICE)
        conv.transcript = (conv.transcript or []) + [{"role": role, "text": text}]
        await self.session.commit()

    async def save_resumption_handle(self, *, session_id: str, handle: str | None) -> None:
        conv = await self._get_conversation(session_id)
        if conv is not None:
            conv.voice_resumption_handle = handle
            await self.session.commit()

    # ── helpers ────────────────────────────────────────────────
    async def _get_conversation(self, session_id: str) -> Conversation | None:
        return (
            await self.session.execute(
                select(Conversation).where(Conversation.session_id == session_id)
            )
        ).scalar_one_or_none()

    async def _ensure_conversation(
        self, session_id: str, user_id: int | None,
        channel: ConversationChannel = ConversationChannel.VOICE,
    ) -> Conversation:
        conv = await self._get_conversation(session_id)
        if conv is None:
            conv = Conversation(session_id=session_id, user_id=user_id, channel=channel)
            self.session.add(conv)
            await self.session.flush()
        elif user_id and conv.user_id is None:
            conv.user_id = user_id
        return conv

    def _knowledge_service(self):
        if self.app is None or not hasattr(self.app, "embedding_client"):
            return None
        from services.knowledge.service import KnowledgeRetrievalService

        return KnowledgeRetrievalService.from_app(self.app, self.session)
