from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException

from core.ratelimit import rate_limit
from schemas.finance import (
    AffordabilityRequest,
    AffordabilityResult,
    PaymentPlanCalcRequest,
    PaymentPlanCalcResult,
)
from services.finance.service import (
    FinanceError,
    calculate_affordability,
    calculate_payment_plan,
)

router = APIRouter(
    prefix="/finance",
    tags=["finance"],
    # Payment maths is server-side and authoritative (§74); the limit is here
    # because the endpoint is public and trivially scriptable.
    dependencies=[Depends(rate_limit("public", "RATE_LIMIT_PUBLIC"))],
)


@router.post("/payment-plan", response_model=PaymentPlanCalcResult)
async def payment_plan(req: PaymentPlanCalcRequest) -> PaymentPlanCalcResult:
    try:
        result = calculate_payment_plan(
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
    except FinanceError as exc:
        raise HTTPException(422, str(exc)) from exc
    return PaymentPlanCalcResult(
        **{**asdict(result), "schedule": [asdict(line) for line in result.schedule]}
    )


@router.post("/affordability", response_model=AffordabilityResult)
async def affordability(req: AffordabilityRequest) -> AffordabilityResult:
    try:
        result = calculate_affordability(
            monthly_budget_egp=req.monthly_budget,
            down_payment_available_egp=req.down_payment_available,
            installment_months=req.installment_months,
            frequency=req.frequency,
            assumed_maintenance_percentage=req.assumed_maintenance_percentage,
            assumed_down_payment_percentage=req.assumed_down_payment_percentage,
        )
    except FinanceError as exc:
        raise HTTPException(422, str(exc)) from exc
    return AffordabilityResult(**asdict(result))
