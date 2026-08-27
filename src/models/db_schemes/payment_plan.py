from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, ForeignKey, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.enums import InstallmentFrequency
from database.base import Base, PKMixin, TimestampMixin
from models.db_schemes.common import jsonb_list, pg_enum

if TYPE_CHECKING:
    from models.db_schemes.project import Project
    from models.db_schemes.unit import Unit


class PaymentPlan(Base, PKMixin, TimestampMixin):
    """A developer payment structure.

    Attached to a project (applies to many units) and/or a specific unit.
    Percentages are 0..100 NUMERIC; amounts are integer piastres (D11).
    Non-regular schedules are expressed in ``custom_schedule`` as a list of
    ``{"month": int, "amount_piastres": int, "label": str}`` entries.
    """

    __tablename__ = "payment_plans"

    project_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unit_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("units.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str | None] = mapped_column(String(160), nullable=True)

    down_payment_percentage: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    down_payment_piastres: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    installment_frequency: Mapped[InstallmentFrequency] = mapped_column(
        pg_enum(InstallmentFrequency, "installment_frequency"),
        default=InstallmentFrequency.MONTHLY,
        nullable=False,
    )
    installment_period_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    installment_piastres: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    balloon_payment_piastres: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    maintenance_percentage: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    maintenance_piastres: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    total_price_piastres: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    custom_schedule: Mapped[list] = mapped_column(
        JSONB, default=jsonb_list, server_default="[]", nullable=False
    )

    project: Mapped[Project] = relationship(back_populates="payment_plans")
    unit: Mapped[Unit | None] = relationship(back_populates="payment_plans")
