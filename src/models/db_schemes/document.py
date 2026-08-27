from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.enums import DocumentStatus, DocumentType, Language
from database.base import Base, PKMixin, TimestampMixin
from models.db_schemes.common import jsonb_dict, pg_enum

if TYPE_CHECKING:
    from models.db_schemes.knowledge import KnowledgeBase
    from models.db_schemes.project import Project


class Document(Base, PKMixin, TimestampMixin):
    """Registry row for an unstructured source ingested into RAG.

    The raw file lives in object storage (``object_key``); chunks/vectors live in
    the knowledge layer. This row carries provenance for source attribution
    (report §40).
    """

    __tablename__ = "documents"

    kb_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    developer_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("developers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    project_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )

    title: Mapped[str] = mapped_column(String(400), nullable=False)
    document_type: Mapped[DocumentType] = mapped_column(
        pg_enum(DocumentType, "document_type"), default=DocumentType.OTHER, nullable=False, index=True
    )
    language: Mapped[Language | None] = mapped_column(pg_enum(Language, "language"), nullable=True)

    object_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    source_name: Mapped[str | None] = mapped_column(String(400), nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    status: Mapped[DocumentStatus] = mapped_column(
        pg_enum(DocumentStatus, "document_status"), default=DocumentStatus.PENDING, nullable=False
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    meta: Mapped[dict] = mapped_column(
        JSONB, default=jsonb_dict, server_default="{}", nullable=False
    )

    knowledge_base: Mapped[KnowledgeBase] = relationship(back_populates="documents")
    project: Mapped[Project | None] = relationship(back_populates="documents")
