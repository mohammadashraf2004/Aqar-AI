"""Deterministic recommendation engine (spec §19, §39).

Weighted sub-scores in [0, 1] combine into a final score in [0, 1]. The LLM
never invents the score. Unavailable units are never recommended; stale
inventory is excluded or flagged per ``INVENTORY_STALE_EXCLUDES_FROM_RECO``.
"""
from __future__ import annotations

import datetime as _dt
import statistics
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.enums import UnitStatus
from core.money import egp_to_piastres
from models.db_schemes.unit import Unit
from repositories.unit_repository import UnitRepository
from schemas.preferences import DeliveryPreference, UserPreferences
from schemas.recommendation import (
    ProjectSummary,
    RecommendationRequest,
    RecommendationResponse,
    UnitOut,
    UnitRecommendation,
)
from schemas.search import UnitSearchRequest
from services.inventory.service import availability_label, is_fresh
from services.property.service import PropertySearchService

_WEIGHT_KEYS = (
    "financial",
    "location",
    "unit",
    "payment",
    "delivery",
    "developer",
    "investment",
)


def load_weights() -> dict[str, float]:
    s = get_settings()
    w = {
        "financial": s.RECO_WEIGHT_FINANCIAL,
        "location": s.RECO_WEIGHT_LOCATION,
        "unit": s.RECO_WEIGHT_UNIT,
        "payment": s.RECO_WEIGHT_PAYMENT,
        "delivery": s.RECO_WEIGHT_DELIVERY,
        "developer": s.RECO_WEIGHT_DEVELOPER,
        "investment": s.RECO_WEIGHT_INVESTMENT,
    }
    total = sum(w.values())
    if abs(total - 1.0) > 1e-6:
        w = {k: v / total for k, v in w.items()}  # normalise defensively
    return w


class RecommendationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.units = UnitRepository(session)

    async def recommend(self, req: RecommendationRequest) -> RecommendationResponse:
        weights = load_weights()
        settings = get_settings()
        days = settings.INVENTORY_FRESHNESS_DAYS

        candidates = await self._candidates(req)
        # hard rule: only available units
        candidates = [u for u in candidates if u.status == UnitStatus.AVAILABLE]
        if settings.INVENTORY_STALE_EXCLUDES_FROM_RECO:
            candidates = [u for u in candidates if is_fresh(u, days=days)]
        total_considered = len(candidates)

        prices_per_m2 = [
            float(u.price_piastres) / float(u.area) for u in candidates if u.area
        ]
        median_ppm2 = statistics.median(prices_per_m2) if prices_per_m2 else None

        scored: list[tuple[float, UnitRecommendation]] = []
        for u in candidates:
            parts, reasons, matched, mismatched = _score_unit(
                u, req.preferences, median_ppm2
            )
            score = sum(parts[k] * weights[k] for k in _WEIGHT_KEYS)
            confidence = _confidence(req.preferences, parts)
            scored.append(
                (
                    score,
                    UnitRecommendation(
                        unit=UnitOut.model_validate(u),
                        project=ProjectSummary.model_validate(u.project),
                        score=round(score, 4),
                        confidence=round(confidence, 3),
                        reasons=reasons,
                        matched_preferences=matched,
                        mismatched_preferences=mismatched,
                        breakdown={k: round(parts[k], 3) for k in _WEIGHT_KEYS},
                        availability_label=availability_label(u, days=days),
                    ),
                )
            )

        from core.observability import RECOMMENDATIONS
        RECOMMENDATIONS.inc()
        scored.sort(key=lambda t: t[0], reverse=True)
        return RecommendationResponse(
            total_considered=total_considered,
            weights={k: round(v, 4) for k, v in weights.items()},
            items=[rec for _s, rec in scored[: req.limit]],
        )

    async def _candidates(self, req: RecommendationRequest) -> list[Unit]:
        if req.unit_ids:
            return await self.units.get_many_full(req.unit_ids)
        search = req.search or UnitSearchRequest()
        search = _search_from_prefs(search, req.preferences)
        res = await PropertySearchService(self.session).search_units(
            search, freshness_days=get_settings().INVENTORY_FRESHNESS_DAYS
        )
        ids = [item.unit.id for item in res.items]
        return await self.units.get_many_full(ids)


def _search_from_prefs(base: UnitSearchRequest, p: UserPreferences) -> UnitSearchRequest:
    """Derive a *permissive* candidate query — scoring, not filtering, ranks fit.

    Budget is widened 30% and bedrooms allow ±1 so near-misses still surface and
    get penalised by the sub-scores. Location is intentionally NOT a hard filter
    (the 20% location weight handles it).
    """
    from decimal import Decimal

    data = base.model_dump()
    if p.budget is not None and data.get("max_price") is None:
        data["max_price"] = (Decimal(p.budget) * Decimal("1.3")).quantize(Decimal("1"))
    if p.bedrooms is not None and data.get("bedrooms") is None and data.get("bedrooms_min") is None:
        data["bedrooms_min"] = max(0, p.bedrooms - 1)
    if p.property_types and not data.get("property_type"):
        data["property_type"] = [t.value for t in p.property_types]
    if p.min_area is not None and data.get("min_area") is None:
        data["min_area"] = p.min_area
    if p.wants_3d and data.get("has_3d") is None:
        data["has_3d"] = True
    data["limit"] = 100
    return UnitSearchRequest(**data)


# ── sub-scores ────────────────────────────────────────────────────
def _score_unit(
    u: Unit, p: UserPreferences, median_ppm2: float | None
) -> tuple[dict[str, float], list[str], list[str], list[str]]:
    reasons: list[str] = []
    matched: list[str] = []
    mismatched: list[str] = []
    parts: dict[str, float] = {}

    # financial fit — price vs budget
    if p.budget is not None:
        budget_p = egp_to_piastres(p.budget)
        if u.price_piastres <= budget_p:
            parts["financial"] = 1.0
            matched.append("budget")
            reasons.append("Within total budget")
        else:
            over = (u.price_piastres - budget_p) / budget_p
            parts["financial"] = max(0.0, 1.0 - over * 2)
            mismatched.append("budget")
    else:
        parts["financial"] = 0.5

    # down payment fit
    if p.down_payment is not None and u.payment_plans:
        dp_avail = egp_to_piastres(p.down_payment)
        best = min(
            (pp.down_payment_piastres for pp in u.payment_plans if pp.down_payment_piastres),
            default=None,
        )
        if best is not None:
            if best <= dp_avail:
                parts["financial"] = min(1.0, parts["financial"] + 0.0)
                matched.append("down_payment")
            else:
                parts["financial"] *= 0.7
                mismatched.append("down_payment")

    # location fit
    parts["location"], loc_reason = _location_fit(u, p)
    if loc_reason:
        (matched if parts["location"] >= 0.75 else mismatched).append("location")
        reasons.append(loc_reason)

    # unit requirements
    parts["unit"] = _unit_fit(u, p, matched, mismatched, reasons)

    # payment plan fit (monthly budget)
    parts["payment"] = _payment_fit(u, p, matched, mismatched, reasons)

    # delivery
    parts["delivery"] = _delivery_fit(u, p, matched, mismatched, reasons)

    # developer reputation
    rep = u.project.developer.reputation_score if u.project and u.project.developer else None
    parts["developer"] = float(rep) / 100.0 if rep is not None else 0.5

    # investment potential — price/m² vs median of the candidate set
    if median_ppm2 and u.area:
        ppm2 = float(u.price_piastres) / float(u.area)
        ratio = ppm2 / median_ppm2
        parts["investment"] = max(0.0, min(1.0, 1.5 - ratio))  # cheaper than median => higher
        if ratio < 0.9:
            reasons.append("Priced below the comparable-set median per m² (ESTIMATE)")
    else:
        parts["investment"] = 0.5

    if u.visualization and u.visualization.has_3d:
        reasons.append("Has a 3D visualization")
        if p.wants_3d:
            matched.append("3d")

    return parts, reasons, matched, mismatched


def _location_fit(u: Unit, p: UserPreferences) -> tuple[float, str | None]:
    if not p.locations:
        return 0.5, None
    proj = u.project
    hay = " ".join(filter(None, [proj.city, proj.area])).lower() if proj else ""
    for loc in p.locations:
        ll = loc.lower().strip()
        if ll and (ll in hay):
            return 1.0, f"In preferred location ({loc})"
    # same city as any preferred token?
    if proj and proj.city and any(proj.city.lower() in loc.lower() for loc in p.locations):
        return 0.6, f"Near a preferred location ({proj.city})"
    return 0.1, "Outside preferred locations"


def _unit_fit(u, p, matched, mismatched, reasons) -> float:
    score = []
    if p.bedrooms is not None and u.bedrooms is not None:
        if u.bedrooms == p.bedrooms:
            score.append(1.0)
            matched.append("bedrooms")
            reasons.append(f"Matches {p.bedrooms}-bedroom requirement")
        elif abs(u.bedrooms - p.bedrooms) == 1:
            score.append(0.5)
        else:
            score.append(0.0)
            mismatched.append("bedrooms")
    if p.property_types:
        if u.property_type in p.property_types:
            score.append(1.0)
            matched.append("property_type")
        else:
            score.append(0.0)
            mismatched.append("property_type")
    if p.min_area is not None and u.area is not None:
        score.append(1.0 if Decimal(str(u.area)) >= p.min_area else 0.3)
    if p.finishing is not None and u.finishing is not None:
        score.append(1.0 if u.finishing == p.finishing else 0.5)
    return sum(score) / len(score) if score else 0.5


def _payment_fit(u, p, matched, mismatched, reasons) -> float:
    if p.monthly_budget is None:
        return 0.5
    if not u.payment_plans:
        return 0.4  # unknown — mild penalty
    budget_p = egp_to_piastres(p.monthly_budget)
    best = min(
        (pp.installment_piastres for pp in u.payment_plans if pp.installment_piastres),
        default=None,
    )
    if best is None:
        return 0.4
    if best <= budget_p:
        matched.append("monthly_payment")
        reasons.append("Fits the monthly payment budget")
        return 1.0
    over = (best - budget_p) / budget_p
    mismatched.append("monthly_payment")
    return max(0.0, 1.0 - over)


def _delivery_fit(u, p, matched, mismatched, reasons) -> float:
    if p.delivery_preference == DeliveryPreference.ANY:
        return 0.5
    today = _dt.date.today()
    horizon = {
        DeliveryPreference.READY: today,
        DeliveryPreference.WITHIN_1Y: today.replace(year=today.year + 1),
        DeliveryPreference.WITHIN_2Y: today.replace(year=today.year + 2),
        DeliveryPreference.WITHIN_3Y: today.replace(year=today.year + 3),
    }[p.delivery_preference]
    dd = u.delivery_date or (u.project.delivery_date if u.project else None)
    if dd is None:
        return 0.4
    if dd <= horizon:
        matched.append("delivery")
        reasons.append(f"Delivers by {dd.isoformat()} — within your timeframe")
        return 1.0
    mismatched.append("delivery")
    months_late = (dd.year - horizon.year) * 12 + (dd.month - horizon.month)
    return max(0.0, 1.0 - months_late / 24.0)


def _confidence(p: UserPreferences, parts: dict[str, float]) -> float:
    """More stated preferences + fewer 'unknown' (0.5) sub-scores => higher confidence."""
    stated = sum(
        x is not None and x != [] and x is not False
        for x in (
            p.budget, p.down_payment, p.monthly_budget, p.locations, p.bedrooms,
            p.property_types, p.min_area,
            None if p.delivery_preference == DeliveryPreference.ANY else True,
            p.finishing,
        )
    )
    coverage = stated / 9.0
    decisiveness = 1.0 - (sum(abs(v - 0.5) < 1e-9 for v in parts.values()) / len(parts))
    return round(0.4 + 0.3 * coverage + 0.3 * decisiveness, 3)
