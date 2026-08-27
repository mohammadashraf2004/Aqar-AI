from __future__ import annotations

import datetime as dt
from decimal import Decimal

import pytest

from core.enums import InstallmentFrequency as F
from services.finance.service import (
    FinanceError,
    calculate_affordability,
    calculate_payment_plan,
)

pytestmark = pytest.mark.unit
M = 100  # piastres per EGP


def _sum(res):
    return sum(line.amount_piastres for line in res.schedule)


def test_monthly_plan_exact_and_balanced():
    res = calculate_payment_plan(
        total_price_egp=Decimal("8000000"),
        down_payment_percentage=Decimal("10"),
        installment_months=48,
        frequency=F.MONTHLY,
    )
    assert res.total_price_piastres == 8_000_000 * M
    assert res.down_payment_piastres == 800_000 * M
    assert res.installment_count == 48
    # base 7,200,000 EGP over 48 -> 150,000 EGP / month exactly
    assert res.per_installment_piastres == 150_000 * M
    assert _sum(res) == res.total_price_piastres          # schedule reconciles to price
    assert res.schedule[0].label == "Down payment"
    assert len(res.schedule) == 49


def test_rounding_remainder_goes_to_last_installment():
    res = calculate_payment_plan(
        total_price_egp=Decimal("1000000"),
        down_payment_egp=Decimal("0"),
        installment_months=3,
        frequency=F.MONTHLY,
    )
    # 100,000,000 piastres / 3 = 33,333,333 r1
    amounts = [line.amount_piastres for line in res.schedule if line.label.startswith("Instal")]
    assert amounts[:-1] == [33_333_333, 33_333_333]
    assert amounts[-1] == 33_333_334
    assert _sum(res) == 100_000_000
    assert "remainder" in " ".join(res.notes)


def test_quarterly_frequency_steps_and_count():
    res = calculate_payment_plan(
        total_price_egp=Decimal("6000000"),
        down_payment_percentage=Decimal("20"),
        installment_months=24,
        frequency=F.QUARTERLY,
    )
    assert res.installment_count == 8
    inst = [line for line in res.schedule if line.label.startswith("Instal")]
    assert [line.due_month for line in inst] == [3, 6, 9, 12, 15, 18, 21, 24]
    assert _sum(res) == res.total_price_piastres


def test_balloon_reduces_installment_base_and_appears_last():
    res = calculate_payment_plan(
        total_price_egp=Decimal("10000000"),
        down_payment_percentage=Decimal("10"),
        installment_months=60,
        frequency=F.ANNUAL,
        balloon_percentage=Decimal("20"),
    )
    assert res.balloon_piastres == 2_000_000 * M
    assert res.instalment_base_piastres == (10_000_000 - 1_000_000 - 2_000_000) * M
    assert res.schedule[-1].label == "Balloon payment"
    assert _sum(res) == res.total_price_piastres


def test_maintenance_is_separate_from_price():
    res = calculate_payment_plan(
        total_price_egp=Decimal("5000000"),
        down_payment_percentage=Decimal("10"),
        installment_months=36,
        maintenance_percentage=Decimal("8"),
    )
    assert res.maintenance_piastres == 400_000 * M
    assert res.total_contract_piastres == (5_000_000 + 400_000) * M
    assert _sum(res) == res.total_price_piastres  # maintenance NOT in the schedule
    assert any("separately" in n for n in res.notes)


def test_due_dates_advance_from_start_date():
    res = calculate_payment_plan(
        total_price_egp=Decimal("1200000"),
        down_payment_egp=Decimal("0"),
        installment_months=12,
        start_date=dt.date(2026, 1, 31),
    )
    inst = [line for line in res.schedule if line.label.startswith("Instal")]
    assert inst[0].due_date == dt.date(2026, 2, 28)  # clamps Feb
    assert inst[-1].due_date == dt.date(2027, 1, 31)


def test_custom_schedule():
    res = calculate_payment_plan(
        total_price_egp=Decimal("1000000"),
        down_payment_egp=Decimal("200000"),
        installment_months=0 if False else 12,  # ignored for custom
        frequency=F.CUSTOM,
        custom_schedule=[
            {"month": 6, "amount": "300000", "label": "milestone 1"},
            {"month": 12, "amount": "500000", "label": "milestone 2"},
        ],
    )
    assert res.installment_count == 2
    assert _sum(res) == res.total_price_piastres


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(total_price_egp=Decimal("0"), down_payment_egp=Decimal("0"), installment_months=12),
        dict(total_price_egp=Decimal("1000000"), down_payment_egp=Decimal("2000000"), installment_months=12),
        dict(total_price_egp=Decimal("1000000"), down_payment_egp=Decimal("0"), installment_months=5, frequency=F.QUARTERLY),
        dict(total_price_egp=Decimal("1000000"), installment_months=12),  # no down given
    ],
)
def test_invalid_inputs_raise(kwargs):
    with pytest.raises(FinanceError):
        calculate_payment_plan(**kwargs)


def test_affordability_basic():
    res = calculate_affordability(
        monthly_budget_egp=Decimal("50000"),
        down_payment_available_egp=Decimal("2500000"),
        installment_months=60,
        assumed_maintenance_percentage=Decimal("0"),
        assumed_down_payment_percentage=Decimal("10"),
    )
    # capacity = 50k * 60 = 3,000,000 EGP -> price_from_instalments = 3,000,000 / 0.9
    # price_from_down = 2,500,000 / 0.1 = 25,000,000 -> instalments bind
    assert res.installment_capacity_piastres == 3_000_000 * M
    assert res.max_unit_price_piastres == pytest.approx(int(3_000_000 * M / Decimal("0.9")), rel=1e-6)
    assert any("ESTIMATE" in a for a in res.assumptions)


def test_affordability_down_payment_can_bind():
    res = calculate_affordability(
        monthly_budget_egp=Decimal("200000"),
        down_payment_available_egp=Decimal("500000"),
        installment_months=60,
        assumed_maintenance_percentage=Decimal("0"),
        assumed_down_payment_percentage=Decimal("10"),
    )
    # price_from_down = 500,000 / 0.1 = 5,000,000 EGP; instalments would allow far more
    assert res.max_unit_price_piastres == 5_000_000 * M


# ── route smoke (no DB) ──
def _finance_client():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api.routes.finance import router

    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    return TestClient(app)


def test_payment_plan_endpoint():
    c = _finance_client()
    r = c.post(
        "/api/v1/finance/payment-plan",
        json={
            "total_price": "8000000",
            "down_payment_percentage": "10",
            "installment_months": 48,
            "frequency": "monthly",
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["per_installment_piastres"] == 15_000_000
    assert sum(x["amount_piastres"] for x in body["schedule"]) == body["total_price_piastres"]


def test_affordability_endpoint():
    c = _finance_client()
    r = c.post(
        "/api/v1/finance/affordability",
        json={
            "monthly_budget": "50000",
            "down_payment_available": "2500000",
            "installment_months": 60,
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["max_unit_price_piastres"] > 0


def test_payment_plan_endpoint_rejects_bad_input():
    c = _finance_client()
    r = c.post(
        "/api/v1/finance/payment-plan",
        json={"total_price": "1000000", "down_payment": "5000000", "installment_months": 12},
    )
    assert r.status_code == 422
