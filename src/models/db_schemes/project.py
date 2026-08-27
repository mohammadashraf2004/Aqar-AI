from __future__ import annotations

import datetime as _dt
import uuid
from typing import TYPE_CHECKING

from geoalchemy2 import Geography
from sqlalchemy import BigInteger, Date, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.enums import PhaseStatus, ProjectStatus, PropertyType
from database.base import Base, PKMixin, TimestampMixin
from models.db_schemes.common import jsonb_list, pg_enum

if TYPE_CHECKING:
    from models.db_schemes.developer import Developer
    from models.db_schemes.document import Document
    from models.db_schemes.payment_plan import PaymentPlan
    from models.db_schemes.unit import Unit


class Project(Base, PKMixin, TimestampMixin):
    """A real-estate development project (compound / standalone building)."""

    __tablename__ = "projects"

    uuid: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), default=uuid.uuid4, unique=True, nullable=False
    )
    developer_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("developers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    city: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    area: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    address: Mapped[str | None] = mapped_column(String(512), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    # PostGIS point; kept in sync from lat/lng by the repository / a trigger (migration 0005).
    location: Mapped[object | None] = mapped_column(
        Geography(geometry_type="POINT", srid=4326), nullable=True
    )

    project_type: Mapped[PropertyType | None] = mapped_column(
        pg_enum(PropertyType, "property_type"), nullable=True
    )
    status: Mapped[ProjectStatus] = mapped_column(
        pg_enum(ProjectStatus, "project_status"),
        default=ProjectStatus.UNDER_CONSTRUCTION,
        nullable=False,
    )
    delivery_date: Mapped[_dt.date | None] = mapped_column(Date, nullable=True)
    starting_price_piastres: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    amenities: Mapped[list] = mapped_column(
        JSONB, default=jsonb_list, server_default="[]", nullable=False
    )
    # object-storage keys for gallery images (frontend resolves to URLs)
    images: Mapped[list] = mapped_column(
        JSONB, default=jsonb_list, server_default="[]", nullable=False
    )

    # Postgres FTS — maintained by trigger ``projects_search_vector_update``
    # (migration eaae6f607c77). See note on Unit.search_vector.
    search_vector: Mapped[str | None] = mapped_column(TSVECTOR, nullable=True)

    developer: Mapped[Developer] = relationship(back_populates="projects")
    phases: Mapped[list[Phase]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    units: Mapped[list[Unit]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    payment_plans: Mapped[list[PaymentPlan]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    documents: Mapped[list[Document]] = relationship(back_populates="project")

    # GeoAlchemy2 auto-creates a GIST spatial index (idx_projects_location).
    __table_args__ = (
        Index("ix_projects_city_area", "city", "area"),
        Index("ix_projects_search_vector", "search_vector", postgresql_using="gin"),
    )


class Phase(Base, PKMixin, TimestampMixin):
    __tablename__ = "phases"

    project_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[PhaseStatus] = mapped_column(
        pg_enum(PhaseStatus, "phase_status"),
        default=PhaseStatus.PLANNING,
        nullable=False,
    )
    delivery_date: Mapped[_dt.date | None] = mapped_column(Date, nullable=True)

    project: Mapped[Project] = relationship(back_populates="phases")
    units: Mapped[list[Unit]] = relationship(back_populates="phase")
