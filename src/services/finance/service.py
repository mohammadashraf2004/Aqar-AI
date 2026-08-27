"""Deterministic finance math (spec §20, §39).

All amounts are integer piastres. Sums are exact — the final regular installment
absorbs any rounding remainder. The LLM explains these numbers; it never
computes them.

Model: Egyptian developer plans are interest-free instalment schedules. Down
payment + regular instalments + optional balloon = unit price. Maintenance is a
separate charge (percentage of price or a fixed amount), due at delivery by
default, and is NOT part of the instalment base.
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from decimal import Decimal

from core.enums import InstallmentFrequency
from core.money import egp_to_piastres

_FREQ_MONTHS = {
    InstallmentFrequency.MONTHLY: 1,
    InstallmentFrequency.QUARTERLY: 3,
    InstallmentFrequency.SEMI_ANNUAL: 6,
    InstallmentFrequency.ANNUAL: 12,
}


class FinanceError(ValueError):
    pass


@dataclass
class InstallmentLine:
    index: int
    due_month: int  # months from contract start
    due_date: _dt.date | None
    label: str
    amount_piastres: int


@dataclass
class PaymentPlanResult:
    total_price_piastres: int
    down_payment_piastres: int
    down_payment_percentage: Decimal
    installment_frequency: InstallmentFrequency
    installment_count: int
    per_installment_piastres: int  # regular instalment; last may differ by remainder
    balloon_piastres: int
    maintenance_piastres: int
    instalment_base_piastres: int  # price - down - balloon, spread over instalments
    total_contract_piastres: int  # price + maintenance
    schedule: list[InstallmentLine]
    notes: list[str] = field(default_factory=list)


def _pct(part: int, whole: int) -> Decimal:
    if whole == 0:
        return Decimal("0")
    return (Decimal(part) / Decimal(whole) * 100).quantize(Decimal("0.01"))


def _resolve_amount(
    *, percentage: Decimal | None, amount_egp: Decimal | None, of_piastres: int, label: str
) -> int:
    if amount_egp is not None:
        return egp_to_piastres(amount_egp)
    if percentage is not None:
        return int((Decimal(of_piastres) * Decimal(percentage) / 100).to_integral_value())
    raise FinanceError(f"provide {label}_percentage or {label}")


def calculate_payment_plan(
    *,
    total_price_egp: Decimal,
    down_payment_percentage: Decimal | None = None,
    down_payment_egp: Decimal | None = None,
    installment_months: int,
    frequency: InstallmentFrequency = InstallmentFrequency.MONTHLY,
    maintenance_percentage: Decimal | None = None,
    maintenance_egp: Decimal | None = None,
    balloon_percentage: Decimal | None = None,
    balloon_egp: Decimal | None = None,
    start_date: _dt.date | None = None,
    custom_schedule: list[dict] | None = None,
) -> PaymentPlanResult:
    price = egp_to_piastres(total_price_egp)
    if price <= 0:
        raise FinanceError("total price must be > 0")

    down = _resolve_amount(
        percentage=down_payment_percentage, amount_egp=down_payment_egp,
        of_piastres=price, label="down_payment",
    )
    if not (0 <= down <= price):
        raise FinanceError("down payment out of range")

    maintenance = 0
    if maintenance_percentage is not None or maintenance_egp is not None:
        maintenance = _resolve_amount(
            percentage=maintenance_percentage, amount_egp=maintenance_egp,
            of_piastres=price, label="maintenance",
        )

    balloon = 0
    if balloon_percentage is not None or balloon_egp is not None:
        balloon = _resolve_amount(
            percentage=balloon_percentage, amount_egp=balloon_egp,
            of_piastres=price, label="balloon",
        )
    if down + balloon > price:
        raise FinanceError("down payment + balloon exceeds price")

    notes: list[str] = []
    schedule: list[InstallmentLine] = []

    schedule.append(
        InstallmentLine(0, 0, start_date, "Down payment", down)
    )

    base = price - down - balloon

    if frequency == InstallmentFrequency.CUSTOM:
        if not custom_schedule:
            raise FinanceError("custom frequency requires custom_schedule")
        total_custom = 0
        for i, entry in enumerate(custom_schedule, start=1):
            month = int(entry["month"])
            amt = egp_to_piastres(entry["amount"]) if "amount" in entry else int(entry["amount_piastres"])
            total_custom += amt
            schedule.append(
                InstallmentLine(
                    i, month, _add_months(start_date, month),
                    entry.get("label") or f"Instalment {i}", amt,
                )
            )
        if total_custom != base:
            notes.append(
                f"custom schedule sums to {total_custom} piastres; instalment base is {base}"
            )
        count = len(custom_schedule)
        per = 0
    else:
        step = _FREQ_MONTHS[frequency]
        if installment_months <= 0 or installment_months % step != 0:
            raise FinanceError(
                f"installment_months must be a positive multiple of {step} for {frequency.value}"
            )
        count = installment_months // step
        if count == 0:
            raise FinanceError("no instalments")
        per = base // count
        remainder = base - per * count
        for i in range(1, count + 1):
            month = i * step
            amt = per + (remainder if i == count else 0)
            schedule.append(
                InstallmentLine(i, month, _add_months(start_date, month), f"Instalment {i}", amt)
            )
        if remainder:
            notes.append(f"final instalment carries a {remainder} piastres rounding remainder")

    if balloon:
        last_month = schedule[-1].due_month
        schedule.append(
            InstallmentLine(
                len(schedule), last_month, _add_months(start_date, last_month), "Balloon payment", balloon
            )
        )

    if maintenance:
        notes.append("maintenance is billed separately (typically at delivery), not part of instalments")

    paid_to_price = sum(x.amount_piastres for x in schedule)
    if paid_to_price != price:
        notes.append(f"schedule sums to {paid_to_price}; price is {price}")

    return PaymentPlanResult(
        total_price_piastres=price,
        down_payment_piastres=down,
        down_payment_percentage=_pct(down, price),
        installment_frequency=frequency,
        installment_count=count,
        per_installment_piastres=per,
        balloon_piastres=balloon,
        maintenance_piastres=maintenance,
        instalment_base_piastres=base,
        total_contract_piastres=price + maintenance,
        schedule=schedule,
        notes=notes,
    )


@dataclass
class AffordabilityResult:
    max_unit_price_piastres: int
    down_payment_available_piastres: int
    installment_capacity_piastres: int
    assumed_maintenance_percentage: Decimal
    monthly_budget_piastres: int
    installment_months: int
    frequency: InstallmentFrequency
    assumptions: list[str]


def calculate_affordability(
    *,
    monthly_budget_egp: Decimal,
    down_payment_available_egp: Decimal,
    installment_months: int,
    frequency: InstallmentFrequency = InstallmentFrequency.MONTHLY,
    assumed_maintenance_percentage: Decimal = Decimal("8"),
    assumed_down_payment_percentage: Decimal = Decimal("10"),
) -> AffordabilityResult:
    if frequency == InstallmentFrequency.CUSTOM:
        raise FinanceError("affordability needs a regular frequency")
    monthly = egp_to_piastres(monthly_budget_egp)
    down_avail = egp_to_piastres(down_payment_available_egp)
    if monthly < 0 or down_avail < 0 or installment_months <= 0:
        raise FinanceError("inputs must be non-negative; installment_months > 0")

    # Interest-free: total instalments the buyer can service over the plan period.
    capacity = monthly * installment_months

    # price = down + instalments, with down >= assumed_down_payment_percentage of price.
    # From capacity as the instalment part: price_from_instalments = capacity / (1 - dp%)
    dp_frac = Decimal(assumed_down_payment_percentage) / 100
    price_from_instalments = int(Decimal(capacity) / (1 - dp_frac)) if dp_frac < 1 else 0
    # price also limited by the down payment the buyer actually has
    price_from_down = int(Decimal(down_avail) / dp_frac) if dp_frac > 0 else price_from_instalments
    max_price = min(price_from_instalments, price_from_down)

    # discount for the separately-billed maintenance the buyer must also cover
    maint_frac = Decimal(assumed_maintenance_percentage) / 100
    if maint_frac > 0:
        max_price = int(Decimal(max_price) / (1 + maint_frac))

    return AffordabilityResult(
        max_unit_price_piastres=max(max_price, 0),
        down_payment_available_piastres=down_avail,
        installment_capacity_piastres=capacity,
        assumed_maintenance_percentage=assumed_maintenance_percentage,
        monthly_budget_piastres=monthly,
        installment_months=installment_months,
        frequency=frequency,
        assumptions=[
            "interest-free instalments (typical Egyptian developer plan)",
            f"assumed down payment ≈ {assumed_down_payment_percentage}% of price",
            f"assumed maintenance ≈ {assumed_maintenance_percentage}% of price, billed separately",
            "ESTIMATE — actual developer terms vary per project",
        ],
    )


def _add_months(base: _dt.date | None, months: int) -> _dt.date | None:
    if base is None:
        return None
    m = base.month - 1 + months
    year = base.year + m // 12
    month = m % 12 + 1
    # clamp day
    day = min(base.day, [31, 29 if _leap(year) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1])
    return _dt.date(year, month, day)


def _leap(y: int) -> bool:
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
