from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, PKMixin, TimestampMixin
from models.db_schemes.common import jsonb_dict

if TYPE_CHECKING:
    from models.db_schemes.project import Project
    from models.db_schemes.user import DeveloperMember


class Developer(Base, PKMixin, TimestampMixin):
    __tablename__ = "developers"

    uuid: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), default=uuid.uuid4, unique=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    slug: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    website: Mapped[str | None] = mapped_column(String(512), nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    contact_information: Mapped[dict] = mapped_column(
        JSONB, default=jsonb_dict, server_default="{}", nullable=False
    )
    # 0..100 platform-assigned reputation; nullable until scored.
    reputation_score: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)

    projects: Mapped[list[Project]] = relationship(
        back_populates="developer", cascade="all, delete-orphan"
    )
    members: Mapped[list[DeveloperMember]] = relationship(
        back_populates="developer", cascade="all, delete-orphan"
    )
