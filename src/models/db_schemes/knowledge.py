"""RAG knowledge layer — migrated from the legacy ``minirag`` schemes.

D2: the legacy ``projects`` table is renamed ``knowledge_bases``; its FK columns
on ``assets`` / ``chunks`` become ``kb_id``. The real-estate domain owns the name
``projects`` (see ``project.py``).

A ``KnowledgeBase`` is a retrieval namespace, optionally attributed to a developer
and/or a real-estate project. Per-namespace vector tables
``collection_<size>_<kb_id>`` are still created imperatively by the vector-store
provider (D3).
"""
from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from pydantic import BaseModel
from sqlalchemy import BigInteger, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.enums import AssetType
from database.base import Base, PKMixin, TimestampMixin

if TYPE_CHECKING:
    from models.db_schemes.document import Document


class KnowledgeBase(Base, PKMixin, TimestampMixin):
    __tablename__ = "knowledge_bases"

    uuid: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), default=uuid.uuid4, unique=True, nullable=False
    )
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    developer_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("developers.id", ondelete="CASCADE"), nullable=True, index=True
    )
    project_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True
    )

    assets: Mapped[list[Asset]] = relationship(
        back_populates="knowledge_base", cascade="all, delete-orphan"
    )
    chunks: Mapped[list[DataChunk]] = relationship(
        back_populates="knowledge_base", cascade="all, delete-orphan"
    )
    documents: Mapped[list[Document]] = relationship(back_populates="knowledge_base")


class Asset(Base, PKMixin, TimestampMixin):
    __tablename__ = "assets"

    uuid: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), default=uuid.uuid4, unique=True, nullable=False
    )
    kb_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_type: Mapped[str] = mapped_column(String, default=AssetType.FILE.value, nullable=False, index=True)
    asset_name: Mapped[str] = mapped_column(String, nullable=False)
    asset_size: Mapped[int] = mapped_column(Integer, nullable=False)
    asset_config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    knowledge_base: Mapped[KnowledgeBase] = relationship(back_populates="assets")
    chunks: Mapped[list[DataChunk]] = relationship(back_populates="asset")

    # legacy read aliases
    @property
    def asset_id(self) -> int:
        return self.id

    @property
    def asset_project_id(self) -> int:
        return self.kb_id


class DataChunk(Base, PKMixin, TimestampMixin):
    __tablename__ = "chunks"

    uuid: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), default=uuid.uuid4, unique=True, nullable=False
    )
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    chunk_metadata: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    chunk_order: Mapped[int] = mapped_column(Integer, nullable=False)

    kb_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="CASCADE"), nullable=True, index=True
    )

    knowledge_base: Mapped[KnowledgeBase] = relationship(back_populates="chunks")
    asset: Mapped[Asset] = relationship(back_populates="chunks")

    __table_args__ = (Index("ix_chunks_kb_asset", "kb_id", "asset_id"),)

    # legacy read aliases
    @property
    def chunk_id(self) -> int:
        return self.id

    @property
    def chunk_project_id(self) -> int:
        return self.kb_id


class RetrievedDocument(BaseModel):
    """Retrieval result. TODO(phase 6): move to schemas/ with citation fields."""

    text: str
    score: float
