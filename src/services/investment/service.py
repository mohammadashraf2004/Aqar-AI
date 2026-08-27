"""Deterministic investment analysis (spec §18, §39).

Every non-DB number is an ESTIMATE or an ASSUMPTION and is labelled as such.
Nothing here is presented as guaranteed. The LLM explains; it does not compute.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.enums import UnitStatus
from models.db_schemes.project import Project
from models.db_schemes.unit import Unit


@dataclass
class InvestmentMetrics:
    unit_id: int | None
    price_piastres: int
    area_m2: float
    price_per_m2_piastres: int  # FACT

    assumed_gross_rental_yield: float
    assumed_vacancy_rate: float
    assumed_mgmt_cost_rate: float
    assumed_annual_appreciation: float

    estimated_annual_gross_rent_piastres: int  # ESTIMATE
    estimated_annual_net_rent_piastres: int  # ESTIMATE
    gross_yield_pct: float  # ESTIMATE
    net_yield_pct: float  # ESTIMATE
    simple_payback_years: float | None  # ESTIMATE
    projected_value_5y_piastres: int  # ASSUMPTION-driven
    projected_total_return_5y_pct: float  # ASSUMPTION-driven

    labels: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def calculate_investment_metrics(
    *,
    price_piastres: int,
    area_m2: float | Decimal,
    annual_maintenance_piastres: int = 0,
    unit_id: int | None = None,
) -> InvestmentMetrics:
    s = get_settings()
    area = float(area_m2)
    if price_piastres <= 0 or area <= 0:
        raise ValueError("price and area must be > 0")

    gy = s.ASSUMED_GROSS_RENTAL_YIELD
    vac = s.ASSUMED_VACANCY_RATE
    mgmt = s.ASSUMED_MGMT_COST_RATE
    appr = s.ASSUMED_ANNUAL_APPRECIATION

    ppm2 = round(price_piastres / area)
    gross_rent = price_piastres * gy
    net_rent = gross_rent * (1 - vac) * (1 - mgmt) - annual_maintenance_piastres
    net_rent = max(net_rent, 0.0)

    value_5y = price_piastres * ((1 + appr) ** 5)
    total_return_5y = ((value_5y - price_piastres) + net_rent * 5) / price_piastres * 100

    return InvestmentMetrics(
        unit_id=unit_id,
        price_piastres=price_piastres,
        area_m2=round(area, 2),
        price_per_m2_piastres=ppm2,
        assumed_gross_rental_yield=gy,
        assumed_vacancy_rate=vac,
        assumed_mgmt_cost_rate=mgmt,
        assumed_annual_appreciation=appr,
        estimated_annual_gross_rent_piastres=round(gross_rent),
        estimated_annual_net_rent_piastres=round(net_rent),
        gross_yield_pct=round(gy * 100, 2),
        net_yield_pct=round(net_rent / price_piastres * 100, 2) if price_piastres else 0.0,
        simple_payback_years=round(price_piastres / net_rent, 1) if net_rent > 0 else None,
        projected_value_5y_piastres=round(value_5y),
        projected_total_return_5y_pct=round(total_return_5y, 1),
        labels={
            "price_per_m2_piastres": "FACT",
            "estimated_annual_gross_rent_piastres": "ESTIMATE",
            "estimated_annual_net_rent_piastres": "ESTIMATE",
            "gross_yield_pct": "ASSUMPTION",
            "net_yield_pct": "ESTIMATE",
            "simple_payback_years": "ESTIMATE",
            "projected_value_5y_piastres": "ASSUMPTION",
            "projected_total_return_5y_pct": "ASSUMPTION",
        },
        notes=[
            f"gross rental yield assumed at {gy * 100:.1f}% — verify against local comparables",
            f"annual appreciation assumed at {appr * 100:.1f}% (nominal EGP) — NOT guaranteed",
            "vacancy, management and maintenance costs are modelled, not quoted",
        ],
    )


@dataclass
class MarketComparables:
    scope: str  # human description of the comparable set
    sample_size: int
    price_per_m2_piastres_min: int | None
    price_per_m2_piastres_median: int | None
    price_per_m2_piastres_max: int | None
    subject_price_per_m2_piastres: int | None
    subject_vs_median_pct: float | None  # negative = cheaper than median
    label: str = "FACT"


class InvestmentService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def market_comparables(self, unit: Unit) -> MarketComparables:
        proj = unit.project
        stmt = (
            select(Unit.price_piastres, Unit.area)
            .join(Project, Unit.project_id == Project.id)
            .where(
                Unit.status == UnitStatus.AVAILABLE,
                Unit.id != unit.id,
                Unit.area > 0,
                Unit.property_type == unit.property_type,
            )
        )
        scope_bits = [unit.property_type.value]
        if proj and proj.city:
            stmt = stmt.where(func.lower(Project.city) == proj.city.lower())
            scope_bits.append(proj.city)
        rows = (await self.session.execute(stmt)).all()
        ppm2 = sorted(round(p / float(a)) for p, a in rows if a)
        subject = round(unit.price_piastres / float(unit.area)) if unit.area else None

        if not ppm2:
            return MarketComparables(
                scope=" · ".join(scope_bits), sample_size=0,
                price_per_m2_piastres_min=None, price_per_m2_piastres_median=None,
                price_per_m2_piastres_max=None, subject_price_per_m2_piastres=subject,
                subject_vs_median_pct=None,
            )
        median = ppm2[len(ppm2) // 2]
        vs = round((subject - median) / median * 100, 1) if subject and median else None
        return MarketComparables(
            scope=" · ".join(scope_bits),
            sample_size=len(ppm2),
            price_per_m2_piastres_min=ppm2[0],
            price_per_m2_piastres_median=median,
            price_per_m2_piastres_max=ppm2[-1],
            subject_price_per_m2_piastres=subject,
            subject_vs_median_pct=vs,
        )


def compare_investment_options(metrics: list[InvestmentMetrics]) -> list[dict]:
    ranked = sorted(
        metrics,
        key=lambda m: (m.net_yield_pct, m.projected_total_return_5y_pct),
        reverse=True,
    )
    return [
        {
            "rank": i + 1,
            "unit_id": m.unit_id,
            "net_yield_pct": m.net_yield_pct,
            "projected_total_return_5y_pct": m.projected_total_return_5y_pct,
            "price_per_m2_piastres": m.price_per_m2_piastres,
        }
        for i, m in enumerate(ranked)
    ]
