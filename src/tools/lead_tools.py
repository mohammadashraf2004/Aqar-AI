from __future__ import annotations

from schemas.preferences import UserPreferences
from services.leads.service import LeadService
from tools.context import ToolContext


async def create_lead(
    ctx: ToolContext,
    preferences: dict | None = None,
    selected_units: list[int] | None = None,
    selected_projects: list[int] | None = None,
    buying_timeline: str | None = None,
) -> dict:
    prefs = UserPreferences(**(preferences or {}))
    lead = await LeadService(ctx.session).create_or_update_lead(
        user_id=ctx.user_id,
        prefs=prefs,
        selected_units=selected_units,
        selected_projects=selected_projects,
        buying_timeline=buying_timeline,
    )
    return {
        "lead_id": lead.id,
        "lead_score": float(lead.lead_score),
        "status": lead.status.value,
        "developer_id": lead.developer_id,
    }


async def request_viewing(
    ctx: ToolContext,
    unit_id: int | None = None,
    project_id: int | None = None,
    preferred_slots: list[str] | None = None,
    contact_name: str | None = None,
    contact_phone: str | None = None,
) -> dict:
    v = await LeadService(ctx.session).request_viewing(
        user_id=ctx.user_id,
        unit_id=unit_id,
        project_id=project_id,
        preferred_slots=preferred_slots,
        contact_name=contact_name,
        contact_phone=contact_phone,
    )
    return {
        "viewing_id": v.id,
        "status": v.status.value,
        "unit_id": v.unit_id,
        "project_id": v.project_id,
        "requested_at": v.requested_at.isoformat(),
    }


async def save_unit(ctx: ToolContext, unit_id: int) -> dict:
    if ctx.user_id is None:
        return {"error": "must be signed in to save units"}
    row = await LeadService(ctx.session).save_unit(user_id=ctx.user_id, unit_id=unit_id)
    return {"saved_unit_id": row.id, "unit_id": row.unit_id}
