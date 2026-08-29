"""Security-relevant persistence: audit trail, token revocation, voice sessions.

These three tables exist for the security spec, not for the product domain:

* ``audit_logs`` — append-only record of who did what to which resource (§57).
  Nothing in the application updates or deletes a row; retention is a scheduled
  job (§102). The application database role should hold INSERT/SELECT here and
  no UPDATE/DELETE (§52).
* ``revoked_tokens`` — jti denylist so logout and refresh-rotation actually
  invalidate a token before its ``exp`` (§9).
* ``voice_sessions`` — per-user Gemini Live session ledger backing the
  concurrency, duration and daily caps in §7.
"""
from __future__ import annotations

import datetime as _dt
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from core.enums import AuditResult, UserRole, VoiceSessionStatus
from database.base import Base, PKMixin
from models.db_schemes.common import jsonb_dict, pg_enum

if TYPE_CHECKING:  # pragma: no cover
    pass


class AuditLog(Base, PKMixin):
    """One immutable-style row per security-relevant action (§57)."""

    __tablename__ = "audit_logs"

    occurred_at: Mapped[_dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    actor_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_role: Mapped[UserRole | None] = mapped_column(
        pg_enum(UserRole, "user_role"), nullable=True
    )
    developer_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("developers.id", ondelete="SET NULL"), nullable=True, index=True
    )

    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource_type: Mapped[str | None] = mapped_column(String(48), nullable=True)
    resource_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    result: Mapped[AuditResult] = mapped_column(
        pg_enum(AuditResult, "audit_result"), default=AuditResult.SUCCESS, nullable=False
    )

    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(256), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    # Never holds credentials, tokens or raw request bodies — see core.audit.
    meta: Mapped[dict] = mapped_column(
        JSONB, default=jsonb_dict, server_default="{}", nullable=False
    )

    __table_args__ = (
        Index("ix_audit_logs_action_time", "action", "occurred_at"),
        Index("ix_audit_logs_actor_time", "actor_id", "occurred_at"),
    )


class RevokedToken(Base, PKMixin):
    """Denylisted JWT ids. Rows are prunable once ``expires_at`` has passed."""

    __tablename__ = "revoked_tokens"

    jti: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[_dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    revoked_at: Mapped[_dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class VoiceSession(Base, PKMixin):
    """Gemini Live session ledger — the basis for §7's abuse limits.

    Holds no audio and no ephemeral token: only who started what, when it
    ended, and why.
    """

    __tablename__ = "voice_sessions"

    session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[VoiceSessionStatus] = mapped_column(
        pg_enum(VoiceSessionStatus, "voice_session_status"),
        default=VoiceSessionStatus.ACTIVE,
        nullable=False,
        index=True,
    )
    started_at: Mapped[_dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    ended_at: Mapped[_dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    termination_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tool_calls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)

    __table_args__ = (
        Index("ix_voice_sessions_user_started", "user_id", "started_at"),
    )
