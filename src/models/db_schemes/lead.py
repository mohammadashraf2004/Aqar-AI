from __future__ import annotations

import datetime as _dt
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.enums import LeadPurpose, LeadStatus, ViewingStatus
from database.base import Base, PKMixin, TimestampMixin
from models.db_schemes.common import jsonb_list, pg_enum

if TYPE_CHECKING:
    from models.db_schemes.user import User


class Lead(Base, PKMixin, TimestampMixin):
    __tablename__ = "leads"

    user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    developer_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("developers.id", ondelete="SET NULL"), nullable=True, index=True
    )

    budget_piastres: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    down_payment_piastres: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    monthly_budget_piastres: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    preferred_locations: Mapped[list] = mapped_column(
        JSONB, default=jsonb_list, server_default="[]", nullable=False
    )
    property_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    bedrooms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    purpose: Mapped[LeadPurpose | None] = mapped_column(
        pg_enum(LeadPurpose, "lead_purpose"), nullable=True
    )
    buying_timeline: Mapped[str | None] = mapped_column(String(60), nullable=True)

    selected_units: Mapped[list] = mapped_column(
        JSONB, default=jsonb_list, server_default="[]", nullable=False
    )
    selected_projects: Mapped[list] = mapped_column(
        JSONB, default=jsonb_list, server_default="[]", nullable=False
    )

    # 0..100 deterministic score from LeadService.
    lead_score: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    status: Mapped[LeadStatus] = mapped_column(
        pg_enum(LeadStatus, "lead_status"), default=LeadStatus.NEW, nullable=False, index=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped[User | None] = relationship(back_populates="leads")
    viewings: Mapped[list[Viewing]] = relationship(
        back_populates="lead", cascade="all, delete-orphan"
    )


class Viewing(Base, PKMixin, TimestampMixin):
    __tablename__ = "viewings"

    lead_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("leads.id", ondelete="CASCADE"), nullable=True, index=True
    )
    user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    unit_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("units.id", ondelete="SET NULL"), nullable=True
    )
    project_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    requested_at: Mapped[_dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    preferred_slots: Mapped[list] = mapped_column(
        JSONB, default=jsonb_list, server_default="[]", nullable=False
    )
    status: Mapped[ViewingStatus] = mapped_column(
        pg_enum(ViewingStatus, "viewing_status"),
        default=ViewingStatus.REQUESTED,
        nullable=False,
        index=True,
    )
    contact_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)

    lead: Mapped[Lead | None] = relationship(back_populates="viewings")


class SavedUnit(Base, PKMixin, TimestampMixin):
    __tablename__ = "saved_units"

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unit_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("units.id", ondelete="CASCADE"), nullable=False, index=True
    )

    user: Mapped[User] = relationship(back_populates="saved_units")

    __table_args__ = (
        UniqueConstraint("user_id", "unit_id", name="uq_saved_units_user_id"),
    )
