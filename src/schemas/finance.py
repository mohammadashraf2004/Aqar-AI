from __future__ import annotations

import datetime as _dt
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from core.enums import InstallmentFrequency
from core.money import piastres_to_egp
from schemas.common import StrictModel


class PaymentPlanCalcRequest(StrictModel):
    total_price: Decimal = Field(gt=0, description="unit price in EGP")
    down_payment_percentage: Decimal | None = Field(default=None, ge=0, le=100)
    down_payment: Decimal | None = Field(default=None, ge=0, description="EGP")
    installment_months: int = Field(gt=0, le=600)
    frequency: InstallmentFrequency = InstallmentFrequency.MONTHLY
    maintenance_percentage: Decimal | None = Field(default=None, ge=0, le=100)
    maintenance: Decimal | None = Field(default=None, ge=0)
    balloon_percentage: Decimal | None = Field(default=None, ge=0, le=100)
    balloon: Decimal | None = Field(default=None, ge=0)
    start_date: _dt.date | None = None
    custom_schedule: list[dict] | None = None

    @model_validator(mode="after")
    def _check(self):
        if self.down_payment_percentage is None and self.down_payment is None:
            raise ValueError("provide down_payment_percentage or down_payment")
        return self


class InstallmentLineOut(BaseModel):
    index: int
    due_month: int
    due_date: _dt.date | None
    label: str
    amount_piastres: int

    @property
    def amount_egp(self) -> Decimal:
        return piastres_to_egp(self.amount_piastres)


class PaymentPlanCalcResult(BaseModel):
    total_price_piastres: int
    down_payment_piastres: int
    down_payment_percentage: Decimal
    installment_frequency: InstallmentFrequency
    installment_count: int
    per_installment_piastres: int
    balloon_piastres: int
    maintenance_piastres: int
    instalment_base_piastres: int
    total_contract_piastres: int
    schedule: list[InstallmentLineOut]
    notes: list[str]


class AffordabilityRequest(StrictModel):
    monthly_budget: Decimal = Field(ge=0, description="EGP per month")
    down_payment_available: Decimal = Field(ge=0, description="EGP")
    installment_months: int = Field(gt=0, le=600)
    frequency: InstallmentFrequency = InstallmentFrequency.MONTHLY
    assumed_maintenance_percentage: Decimal = Field(default=Decimal("8"), ge=0, le=100)
    assumed_down_payment_percentage: Decimal = Field(default=Decimal("10"), gt=0, le=100)


class AffordabilityResult(BaseModel):
    max_unit_price_piastres: int
    down_payment_available_piastres: int
    installment_capacity_piastres: int
    assumed_maintenance_percentage: Decimal
    monthly_budget_piastres: int
    installment_months: int
    frequency: InstallmentFrequency
    assumptions: list[str]
