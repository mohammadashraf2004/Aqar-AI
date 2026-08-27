"""Lead + viewing service (spec §23). Scoring detail is expanded in Phase 10."""
from __future__ import annotations

import datetime as _dt

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.enums import LeadStatus
from core.money import egp_to_piastres
from models.db_schemes.lead import Lead, SavedUnit, Viewing
from models.db_schemes.unit import Unit
from repositories.lead_repository import LeadRepository
from schemas.preferences import UserPreferences


def _p(egp) -> int | None:
    return None if egp is None else egp_to_piastres(egp)


def score_lead(lead: Lead, *, has_viewing: bool = False, has_contact: bool = False) -> float:
    """0..100 deterministic lead score (spec §23)."""
    score = 0.0
    if lead.budget_piastres:
        score += 18
    if lead.down_payment_piastres:
        score += 14
    if lead.monthly_budget_piastres:
        score += 8
    if lead.bedrooms is not None or lead.property_type:
        score += 8
    if lead.preferred_locations:
        score += 8
    if lead.selected_units:
        score += 14
    if lead.buying_timeline:
        score += 10
    if _timeline_is_soon(lead.buying_timeline):
        score += 4
    if has_viewing:
        score += 10
    if has_contact:
        score += 6
    return round(min(score, 100.0), 2)


def _timeline_is_soon(timeline: str | None) -> bool:
    if not timeline:
        return False
    t = timeline.lower()
    return any(
        k in t
        for k in ("now", "asap", "immediate", "this month", "1 month", "حالا", "فورا", "قريب", "الشهر")
    )


class LeadService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_or_update_lead(
        self,
        *,
        user_id: int | None,
        prefs: UserPreferences,
        selected_units: list[int] | None = None,
        selected_projects: list[int] | None = None,
        buying_timeline: str | None = None,
        developer_id: int | None = None,
    ) -> Lead:
        lead: Lead | None = None
        if user_id is not None:
            lead = (
                await self.session.execute(
                    select(Lead)
                    .where(Lead.user_id == user_id, Lead.status.in_(
                        [LeadStatus.NEW, LeadStatus.QUALIFIED, LeadStatus.CONTACTED]
                    ))
                    .order_by(Lead.created_at.desc())
                )
            ).scalars().first()
        if lead is None:
            lead = Lead(
                user_id=user_id, preferred_locations=[], selected_units=[], selected_projects=[]
            )
            self.session.add(lead)

        lead.budget_piastres = _p(prefs.budget) or lead.budget_piastres
        lead.down_payment_piastres = _p(prefs.down_payment) or lead.down_payment_piastres
        lead.monthly_budget_piastres = _p(prefs.monthly_budget) or lead.monthly_budget_piastres
        lead.preferred_locations = prefs.locations or lead.preferred_locations or []
        lead.bedrooms = prefs.bedrooms if prefs.bedrooms is not None else lead.bedrooms
        lead.property_type = (
            prefs.property_types[0].value if prefs.property_types else lead.property_type
        )
        lead.purpose = prefs.purpose or lead.purpose
        if selected_units:
            lead.selected_units = sorted(set((lead.selected_units or []) + selected_units))
        if selected_projects:
            lead.selected_projects = sorted(set((lead.selected_projects or []) + selected_projects))
        if buying_timeline:
            lead.buying_timeline = buying_timeline
        if developer_id:
            lead.developer_id = developer_id
        elif lead.developer_id is None and lead.selected_units:
            lead.developer_id = await self._developer_for_unit(lead.selected_units[0])

        await self.session.flush()
        has_viewing = bool(
            (
                await self.session.execute(
                    select(Viewing.id).where(Viewing.lead_id == lead.id).limit(1)
                )
            ).first()
        )
        lead.lead_score = score_lead(lead, has_viewing=has_viewing)
        if lead.lead_score >= 60 and lead.status == LeadStatus.NEW:
            lead.status = LeadStatus.QUALIFIED
        await self.session.commit()
        from core.observability import LEADS_CREATED
        LEADS_CREATED.inc()
        return await LeadRepository(self.session).get_full(lead.id)  # type: ignore[return-value]

    async def request_viewing(
        self,
        *,
        user_id: int | None,
        unit_id: int | None = None,
        project_id: int | None = None,
        preferred_slots: list[str] | None = None,
        contact_name: str | None = None,
        contact_phone: str | None = None,
        lead_id: int | None = None,
    ) -> Viewing:
        dev_id = await self._developer_for_unit(unit_id) if unit_id else None
        if dev_id is None and project_id is not None:
            from models.db_schemes.project import Project

            proj = await self.session.get(Project, project_id)
            dev_id = proj.developer_id if proj else None
        if lead_id is None and user_id is not None:
            lead = (
                await self.session.execute(
                    select(Lead).where(Lead.user_id == user_id).order_by(Lead.created_at.desc())
                )
            ).scalars().first()
            lead_id = lead.id if lead else None
        viewing = Viewing(
            lead_id=lead_id,
            user_id=user_id,
            unit_id=unit_id,
            project_id=project_id,
            requested_at=_dt.datetime.now(_dt.timezone.utc),
            preferred_slots=preferred_slots or [],
            contact_name=contact_name,
            contact_phone=contact_phone,
        )
        self.session.add(viewing)
        if lead_id:
            lead = await self.session.get(Lead, lead_id)
            if lead:
                lead.status = LeadStatus.VIEWING_SCHEDULED
                if dev_id and not lead.developer_id:
                    lead.developer_id = dev_id
                lead.lead_score = score_lead(
                    lead, has_viewing=True, has_contact=bool(contact_phone)
                )
        await self.session.commit()
        await self.session.refresh(viewing)
        from core.observability import VIEWINGS_REQUESTED
        VIEWINGS_REQUESTED.inc()
        return viewing

    async def update_lead(
        self, lead_id: int, *, status: LeadStatus | None = None, notes: str | None = None
    ) -> Lead | None:
        lead = await self.session.get(Lead, lead_id)
        if lead is None:
            return None
        if status is not None:
            lead.status = status
        if notes is not None:
            lead.notes = notes
        await self.session.commit()
        await self.session.refresh(lead)
        return lead

    async def save_unit(self, *, user_id: int, unit_id: int) -> SavedUnit:
        existing = (
            await self.session.execute(
                select(SavedUnit).where(
                    SavedUnit.user_id == user_id, SavedUnit.unit_id == unit_id
                )
            )
        ).scalar_one_or_none()
        if existing:
            return existing
        row = SavedUnit(user_id=user_id, unit_id=unit_id)
        self.session.add(row)
        await self.session.commit()
        await self.session.refresh(row)
        return row

    async def _developer_for_unit(self, unit_id: int | None) -> int | None:
        if unit_id is None:
            return None
        unit = await self.session.get(Unit, unit_id)
        if unit is None:
            return None
        from models.db_schemes.project import Project

        proj = await self.session.get(Project, unit.project_id)
        return proj.developer_id if proj else None
