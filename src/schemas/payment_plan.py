from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from core.enums import InstallmentFrequency
from core.money import piastres_to_egp
from schemas.common import ORMModel, StrictModel


class ScheduleEntry(BaseModel):
    month: int = Field(ge=0)
    amount: Decimal = Field(ge=0)  # EGP
    label: str | None = None


class PaymentPlanCreate(StrictModel):
    unit_id: int | None = None
    name: str | None = Field(default=None, max_length=160)
    down_payment_percentage: Decimal | None = Field(default=None, ge=0, le=100)
    down_payment: Decimal | None = Field(default=None, ge=0)  # EGP
    installment_frequency: InstallmentFrequency = InstallmentFrequency.MONTHLY
    installment_period_months: int | None = Field(default=None, ge=1, le=600)
    installment_amount: Decimal | None = Field(default=None, ge=0)  # EGP
    balloon_payment: Decimal | None = Field(default=None, ge=0)  # EGP
    maintenance_percentage: Decimal | None = Field(default=None, ge=0, le=100)
    maintenance_amount: Decimal | None = Field(default=None, ge=0)  # EGP
    total_price: Decimal | None = Field(default=None, ge=0)  # EGP
    custom_schedule: list[ScheduleEntry] = Field(default_factory=list)

    @model_validator(mode="after")
    def _custom_needs_schedule(self):
        if self.installment_frequency == InstallmentFrequency.CUSTOM and not self.custom_schedule:
            raise ValueError("custom_schedule is required when installment_frequency is 'custom'")
        if (
            self.down_payment_percentage is None
            and self.down_payment is None
        ):
            raise ValueError("provide down_payment_percentage or down_payment")
        return self


class PaymentPlanOut(ORMModel):
    id: int
    project_id: int
    unit_id: int | None
    name: str | None
    down_payment_percentage: Decimal | None
    down_payment_piastres: int | None
    installment_frequency: InstallmentFrequency
    installment_period_months: int | None
    installment_piastres: int | None
    balloon_payment_piastres: int | None
    maintenance_percentage: Decimal | None
    maintenance_piastres: int | None
    total_price_piastres: int | None
    custom_schedule: list

    @property
    def total_price_egp(self) -> Decimal | None:
        return None if self.total_price_piastres is None else piastres_to_egp(self.total_price_piastres)
