from __future__ import annotations

import datetime as _dt
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.enums import (
    Finishing,
    ModelFormat,
    PropertyType,
    UnitStatus,
    VerificationSource,
    VisualizationStatus,
)
from database.base import Base, PKMixin, TimestampMixin
from models.db_schemes.common import jsonb_list, pg_enum

if TYPE_CHECKING:
    from models.db_schemes.payment_plan import PaymentPlan
    from models.db_schemes.project import Phase, Project


class Unit(Base, PKMixin, TimestampMixin):
    __tablename__ = "units"

    uuid: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), default=uuid.uuid4, unique=True, nullable=False
    )
    project_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    phase_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("phases.id", ondelete="SET NULL"), nullable=True, index=True
    )

    unit_number: Mapped[str] = mapped_column(String(64), nullable=False)
    property_type: Mapped[PropertyType] = mapped_column(
        pg_enum(PropertyType, "property_type"), nullable=False, index=True
    )
    area: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)  # m²
    bedrooms: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    bathrooms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    floor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    view: Mapped[str | None] = mapped_column(String(120), nullable=True)
    finishing: Mapped[Finishing | None] = mapped_column(
        pg_enum(Finishing, "finishing"), nullable=True
    )

    price_piastres: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    currency: Mapped[str] = mapped_column(String(3), default="EGP", nullable=False)
    maintenance_fee_piastres: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    images: Mapped[list] = mapped_column(
        JSONB, default=jsonb_list, server_default="[]", nullable=False
    )

    status: Mapped[UnitStatus] = mapped_column(
        pg_enum(UnitStatus, "unit_status"), default=UnitStatus.AVAILABLE, nullable=False, index=True
    )
    delivery_date: Mapped[_dt.date | None] = mapped_column(Date, nullable=True)

    # ── Inventory verification (report §7 / migration 0007) ──
    last_verified_at: Mapped[_dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    price_verified_at: Mapped[_dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    availability_verified_at: Mapped[_dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_source: Mapped[VerificationSource | None] = mapped_column(
        pg_enum(VerificationSource, "verification_source"), nullable=True
    )

    # Postgres FTS (Phase 3). 'simple' config = no stemming — works for AR + EN
    # keyword matching. Maintained by trigger ``units_search_vector_update``
    # (migration eaae6f607c77); to_tsvector(regconfig,...) is not IMMUTABLE so a
    # GENERATED column can't be used.
    search_vector: Mapped[str | None] = mapped_column(TSVECTOR, nullable=True)

    project: Mapped[Project] = relationship(back_populates="units")
    phase: Mapped[Phase | None] = relationship(back_populates="units")
    payment_plans: Mapped[list[PaymentPlan]] = relationship(
        back_populates="unit", cascade="all, delete-orphan"
    )
    visualization: Mapped[UnitVisualization | None] = relationship(
        back_populates="unit", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("project_id", "unit_number", name="uq_units_project_id_unit_number"),
        Index("ix_units_project_status", "project_id", "status"),
        Index("ix_units_bedrooms_price", "bedrooms", "price_piastres"),
        Index("ix_units_status_avail_verified", "status", "availability_verified_at"),
        Index("ix_units_search_vector", "search_vector", postgresql_using="gin"),
    )


class UnitVisualization(Base, PKMixin, TimestampMixin):
    """3D / floor-plan / virtual-tour pointers. Files live in object storage only.

    Principle 6: 3D assets never enter Postgres or the RAG pipeline — only this row.
    """

    __tablename__ = "unit_visualizations"

    unit_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("units.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    has_3d: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    object_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    model_format: Mapped[ModelFormat | None] = mapped_column(
        pg_enum(ModelFormat, "model_format"), nullable=True
    )
    thumbnail_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    floor_plan_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    virtual_tour_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    visualization_status: Mapped[VisualizationStatus] = mapped_column(
        pg_enum(VisualizationStatus, "visualization_status"),
        default=VisualizationStatus.UNAVAILABLE,
        nullable=False,
    )

    unit: Mapped[Unit] = relationship(back_populates="visualization")
