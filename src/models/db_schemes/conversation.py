from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.enums import ConversationChannel, Language
from database.base import Base, PKMixin, TimestampMixin
from models.db_schemes.common import jsonb_dict, jsonb_list, pg_enum

if TYPE_CHECKING:
    from models.db_schemes.user import User


class Conversation(Base, PKMixin, TimestampMixin):
    """Shared text + voice conversation state (report §34).

    ``state`` holds the extracted preference profile (budget, locations,
    bedrooms, purpose, selected_units, …). Both the text graph and the Gemini
    Live session read and write the same row, keyed by ``session_id``.
    LangGraph message checkpoints live in their own checkpointer tables.
    """

    __tablename__ = "conversations"

    session_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    channel: Mapped[ConversationChannel] = mapped_column(
        pg_enum(ConversationChannel, "conversation_channel"),
        default=ConversationChannel.TEXT,
        nullable=False,
    )
    language: Mapped[Language | None] = mapped_column(pg_enum(Language, "language"), nullable=True)

    state: Mapped[dict] = mapped_column(
        JSONB, default=jsonb_dict, server_default="{}", nullable=False
    )
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    transcript: Mapped[list] = mapped_column(
        JSONB, default=jsonb_list, server_default="[]", nullable=False
    )
    # Gemini Live session-resumption handle (never logged).
    voice_resumption_handle: Mapped[str | None] = mapped_column(String(512), nullable=True)

    user: Mapped[User | None] = relationship()
