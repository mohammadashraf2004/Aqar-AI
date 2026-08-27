from __future__ import annotations

from dataclasses import asdict
from decimal import Decimal

from core.money import piastres_to_egp
from schemas.finance import AffordabilityRequest, PaymentPlanCalcRequest
from services.finance.service import (
    FinanceError,
)
from services.finance.service import (
    calculate_affordability as _affordability,
)
from services.finance.service import (
    calculate_payment_plan as _payment_plan,
)
from tools.context import ToolContext


async def calculate_payment_plan(ctx: ToolContext, **kwargs) -> dict:
    try:
        req = PaymentPlanCalcRequest(**kwargs)
        res = _payment_plan(
            total_price_egp=req.total_price,
            down_payment_percentage=req.down_payment_percentage,
            down_payment_egp=req.down_payment,
            installment_months=req.installment_months,
            frequency=req.frequency,
            maintenance_percentage=req.maintenance_percentage,
            maintenance_egp=req.maintenance,
            balloon_percentage=req.balloon_percentage,
            balloon_egp=req.balloon,
            start_date=req.start_date,
            custom_schedule=req.custom_schedule,
        )
    except (FinanceError, ValueError) as exc:
        return {"error": str(exc)}
    d = asdict(res)
    d["schedule"] = [
        {**asdict(line), "amount_egp": float(piastres_to_egp(line.amount_piastres))}
        for line in res.schedule
    ]
    d["down_payment_egp"] = float(piastres_to_egp(res.down_payment_piastres))
    d["per_installment_egp"] = float(piastres_to_egp(res.per_installment_piastres))
    return d


async def calculate_affordability(ctx: ToolContext, **kwargs) -> dict:
    try:
        req = AffordabilityRequest(**kwargs)
        res = _affordability(
            monthly_budget_egp=req.monthly_budget,
            down_payment_available_egp=req.down_payment_available,
            installment_months=req.installment_months,
            frequency=req.frequency,
            assumed_maintenance_percentage=req.assumed_maintenance_percentage,
            assumed_down_payment_percentage=req.assumed_down_payment_percentage,
        )
    except (FinanceError, ValueError) as exc:
        return {"error": str(exc)}
    d = asdict(res)
    d["max_unit_price_egp"] = float(piastres_to_egp(res.max_unit_price_piastres))
    return d


def _dec(v) -> Decimal | None:
    return None if v is None else Decimal(str(v))
