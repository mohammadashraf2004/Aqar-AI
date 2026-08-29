"""Gemini Live orchestration (spec §24–34; security spec §6–7, §80).

Voice and text share EVERYTHING below the transport: the same
``tools.registry``, services, repositories, database, RAG, recommendation,
finance and lead logic, and the same ``conversations`` row for state.

Security posture for this channel:

* The permanent ``GEMINI_API_KEY`` never leaves the backend. The browser gets a
  single-use, short-TTL ephemeral token, minted only for an authenticated user
  (§6). The token is never logged and never stored.
* A stolen session must not become an unlimited API bill, so token minting is
  capped three ways — concurrent sessions, sessions per day, and session
  duration — and every session is recorded in ``voice_sessions`` with its
  termination reason (§7).
* ``session_id`` is supplied by the client and is therefore not proof of
  anything. Every voice call resolves the conversation and checks it belongs to
  the caller before doing any work (§80).
* Tool calls arriving from the model go through the same ``call_tool``
  authorization and argument validation as the text agents (§24–25); the voice
  channel gets no privileged path.
"""
from __future__ import annotations

import datetime as _dt
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.enums import ConversationChannel, VoiceSessionStatus
from models.db_schemes.audit import VoiceSession
from models.db_schemes.conversation import Conversation
from stores.llm.templates.template_parser import TemplateParser
from tools.context import Principal, ToolBudget, ToolContext
from tools.registry import call_tool, gemini_declarations
from voice.gemini_live import EphemeralToken, live_session_config, mint_ephemeral_token


class VoiceAccessError(Exception):
    """Session ownership or abuse-limit failure."""

    def __init__(self, message: str, *, status_code: int = 403) -> None:
        super().__init__(message)
        self.status_code = status_code


class GeminiLiveService:
    def __init__(self, session: AsyncSession, *, app=None) -> None:
        self.session = session
        self.app = app

    # ── system prompt ───────────────────────────────────────────
    def system_instruction(self, language: str = "ar") -> str:
        # pick the template locale by the requested language, not the app default
        from core.ai_guardrails import INSTRUCTION_PRIORITY_NOTICE

        tp = TemplateParser(
            language=language if language in ("ar", "en") else get_settings().PRIMARY_LANG,
            default_language=get_settings().DEFAULT_LANG,
        )
        text = tp.get("voice", "system_prompt", {"language": language})
        base = text or "You are a professional Egyptian real-estate voice consultant."
        # The Live session receives tool output and retrieved documents; the
        # same instruction-priority rule applies there as in text (§86–87).
        return f"{base}\n\n{INSTRUCTION_PRIORITY_NOTICE}"

    # ── token minting ───────────────────────────────────────────
    async def create_session_token(
        self,
        *,
        user_id: int,
        session_id: str | None,
        language: str = "ar",
        principal: Principal | None = None,
        ip: str | None = None,
    ) -> dict:
        await self._enforce_session_limits(user_id)

        session_id = session_id or f"sess_{uuid.uuid4().hex[:16]}"
        await self._ensure_conversation(session_id, user_id)

        # Config first: the token's constraints are what the Live API actually
        # honours, so it has to be minted *around* this config, not beside it.
        cfg = live_session_config(
            system_instruction=self.system_instruction(language),
            # Only the tools this caller may actually invoke are declared (§24).
            tool_declarations=gemini_declarations(principal or Principal(user_id=user_id)),
        )
        tok: EphemeralToken = mint_ephemeral_token(session_id=session_id, live_config=cfg)

        self.session.add(
            VoiceSession(session_id=session_id, user_id=user_id, ip=ip)
        )
        await self.session.commit()

        from core.observability import VOICE_TOKENS

        VOICE_TOKENS.inc()
        s = get_settings()
        return {
            # The token itself is returned to the caller and nowhere else — not
            # logged, not persisted, not echoed into the audit trail (§6, §56).
            "token": tok.token,
            "expires_at": tok.expires_at,
            "session_id": session_id,
            "model": s.GEMINI_LIVE_MODEL,
            "voice": s.GEMINI_LIVE_VOICE,
            "input_sample_rate": s.GEMINI_LIVE_INPUT_SAMPLE_RATE,
            "output_sample_rate": s.GEMINI_LIVE_OUTPUT_SAMPLE_RATE,
            "max_session_seconds": s.VOICE_MAX_SESSION_SECONDS,
            "config": cfg,
        }

    # ── abuse limits (§7) ───────────────────────────────────────
    async def _enforce_session_limits(self, user_id: int) -> None:
        s = get_settings()
        now = _dt.datetime.now(_dt.timezone.utc)

        # Sessions that outran the duration cap are retired before counting, so
        # a client that never says goodbye cannot pin the concurrency slot.
        await self._expire_stale(user_id, now)

        active = await self.session.scalar(
            select(func.count())
            .select_from(VoiceSession)
            .where(
                VoiceSession.user_id == user_id,
                VoiceSession.status == VoiceSessionStatus.ACTIVE,
            )
        )
        if int(active or 0) >= s.VOICE_MAX_CONCURRENT_SESSIONS:
            self._deny(user_id, "concurrent_limit")

        since = now - _dt.timedelta(days=1)
        today = await self.session.scalar(
            select(func.count())
            .select_from(VoiceSession)
            .where(VoiceSession.user_id == user_id, VoiceSession.started_at >= since)
        )
        if int(today or 0) >= s.VOICE_MAX_SESSIONS_PER_DAY:
            self._deny(user_id, "daily_limit")

    def _deny(self, user_id: int, reason: str) -> None:
        from core.audit import VOICE_SESSION_DENIED, log_security_event

        log_security_event(VOICE_SESSION_DENIED, user_id=user_id, reason=reason)
        raise VoiceAccessError(
            "voice session limit reached — please try again later", status_code=429
        )

    async def _expire_stale(self, user_id: int, now: _dt.datetime) -> None:
        s = get_settings()
        cutoff = now - _dt.timedelta(seconds=s.VOICE_MAX_SESSION_SECONDS)
        rows = (
            (
                await self.session.execute(
                    select(VoiceSession).where(
                        VoiceSession.user_id == user_id,
                        VoiceSession.status == VoiceSessionStatus.ACTIVE,
                        VoiceSession.started_at < cutoff,
                    )
                )
            )
            .scalars()
            .all()
        )
        for row in rows:
            self._close(row, now, VoiceSessionStatus.EXPIRED, "duration_cap")
        if rows:
            await self.session.commit()

    @staticmethod
    def _close(
        row: VoiceSession,
        now: _dt.datetime,
        status: VoiceSessionStatus,
        reason: str,
    ) -> None:
        row.status = status
        row.ended_at = now
        started = row.started_at
        if started is not None:
            if started.tzinfo is None:
                started = started.replace(tzinfo=_dt.timezone.utc)
            row.duration_seconds = int((now - started).total_seconds())
        row.termination_reason = reason

    async def end_session(self, *, session_id: str, user_id: int, reason: str = "client") -> None:
        row = await self._voice_session(session_id, user_id)
        if row is None or row.status != VoiceSessionStatus.ACTIVE:
            return
        self._close(row, _dt.datetime.now(_dt.timezone.utc), VoiceSessionStatus.ENDED, reason)
        await self.session.commit()
        from core.audit import VOICE_SESSION_ENDED, log_security_event

        log_security_event(
            VOICE_SESSION_ENDED,
            user_id=user_id,
            duration_seconds=row.duration_seconds,
            tool_calls=row.tool_calls,
            reason=reason,
        )

    async def _voice_session(self, session_id: str, user_id: int) -> VoiceSession | None:
        return (
            await self.session.execute(
                select(VoiceSession)
                .where(
                    VoiceSession.session_id == session_id,
                    VoiceSession.user_id == user_id,
                )
                .order_by(VoiceSession.started_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

    # ── tool bridge (spec §28) ──────────────────────────────────
    async def execute_tool(
        self,
        *,
        user_id: int,
        session_id: str,
        name: str,
        args: dict,
        principal: Principal | None = None,
    ) -> dict:
        conv = await self._owned_conversation(session_id, user_id)
        kb_id = (conv.state or {}).get("kb_id")

        voice_row = await self._voice_session(session_id, user_id)
        if voice_row is not None:
            if voice_row.status != VoiceSessionStatus.ACTIVE:
                raise VoiceAccessError("voice session is no longer active", status_code=409)
            voice_row.tool_calls += 1

        ctx = ToolContext(
            session=self.session,
            user_id=user_id,
            kb_id=kb_id,
            knowledge_service=self._knowledge_service(),
            principal=principal or Principal(user_id=user_id),
            budget=ToolBudget(),
        )
        result = await call_tool(name, ctx, **(args or {}))

        # keep the shared preference profile in sync when the model asserts one
        if name in ("recommend_units", "create_lead") and "preferences" in (args or {}):
            proposed = (args or {}).get("preferences")
            if isinstance(proposed, dict):
                state = dict(conv.state or {})
                state["preferences"] = {**state.get("preferences", {}), **proposed}
                conv.state = state
        await self.session.commit()
        return result

    # ── transcript persistence (spec §31) ──────────────────────
    async def append_transcript(
        self, *, session_id: str, user_id: int, role: str, text: str
    ) -> None:
        if not get_settings().VOICE_STORE_TRANSCRIPTS:
            return
        conv = await self._ensure_conversation(session_id, user_id, ConversationChannel.VOICE)
        conv.transcript = (conv.transcript or []) + [{"role": role, "text": text}]
        await self.session.commit()

    async def save_resumption_handle(
        self, *, session_id: str, user_id: int, handle: str | None
    ) -> None:
        conv = await self._owned_conversation(session_id, user_id)
        conv.voice_resumption_handle = handle
        await self.session.commit()

    # ── helpers ────────────────────────────────────────────────
    async def _get_conversation(self, session_id: str) -> Conversation | None:
        return (
            await self.session.execute(
                select(Conversation).where(Conversation.session_id == session_id)
            )
        ).scalar_one_or_none()

    async def _owned_conversation(self, session_id: str, user_id: int) -> Conversation:
        """Resolve a conversation the caller owns, or 404 (§80).

        404 rather than 403: telling an attacker that a session id exists but
        is not theirs is already a leak.
        """
        conv = await self._get_conversation(session_id)
        if conv is None or (conv.user_id is not None and conv.user_id != user_id):
            raise VoiceAccessError("voice session not found", status_code=404)
        if conv.user_id is None:
            conv.user_id = user_id
        return conv

    async def _ensure_conversation(
        self,
        session_id: str,
        user_id: int,
        channel: ConversationChannel = ConversationChannel.VOICE,
    ) -> Conversation:
        conv = await self._get_conversation(session_id)
        if conv is None:
            conv = Conversation(session_id=session_id, user_id=user_id, channel=channel)
            self.session.add(conv)
            await self.session.flush()
            return conv
        if conv.user_id is not None and conv.user_id != user_id:
            raise VoiceAccessError("voice session not found", status_code=404)
        if conv.user_id is None:
            conv.user_id = user_id
        return conv

    def _knowledge_service(self):
        if self.app is None or not hasattr(self.app, "embedding_client"):
            return None
        from services.knowledge.service import KnowledgeRetrievalService

        return KnowledgeRetrievalService.from_app(self.app, self.session)
