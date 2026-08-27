from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response

from api.dependencies.auth import CurrentUser, DbSession, OptionalUser
from repositories.lead_repository import LeadRepository, SavedUnitRepository
from schemas.lead import LeadCreate, LeadOut, ViewingCreate, ViewingOut
from services.leads.service import LeadService

router = APIRouter(tags=["leads"])


@router.post("/leads", response_model=LeadOut, status_code=201)
async def create_lead(body: LeadCreate, session: DbSession, user: OptionalUser) -> LeadOut:
    lead = await LeadService(session).create_or_update_lead(
        user_id=user.id if user else None,
        prefs=body.preferences,
        selected_units=body.selected_units or None,
        selected_projects=body.selected_projects or None,
        buying_timeline=body.buying_timeline,
    )
    return LeadOut.model_validate(lead)


@router.post("/viewings", response_model=ViewingOut, status_code=201)
async def request_viewing(
    body: ViewingCreate, session: DbSession, user: OptionalUser
) -> ViewingOut:
    if body.unit_id is None and body.project_id is None:
        raise HTTPException(422, "provide unit_id or project_id")
    v = await LeadService(session).request_viewing(
        user_id=user.id if user else None,
        unit_id=body.unit_id,
        project_id=body.project_id,
        preferred_slots=body.preferred_slots,
        contact_name=body.contact_name,
        contact_phone=body.contact_phone,
    )
    return ViewingOut.model_validate(v)


@router.get("/me/leads", response_model=list[LeadOut])
async def my_leads(session: DbSession, user: CurrentUser) -> list[LeadOut]:
    rows = await LeadRepository(session).for_user(user.id)
    return [LeadOut.model_validate(x) for x in rows]


@router.post("/units/{unit_id}/save", status_code=201)
async def save_unit(unit_id: int, session: DbSession, user: CurrentUser) -> dict:
    row = await LeadService(session).save_unit(user_id=user.id, unit_id=unit_id)
    return {"saved_unit_id": row.id, "unit_id": row.unit_id}


@router.delete("/units/{unit_id}/save", status_code=204)
async def unsave_unit(unit_id: int, session: DbSession, user: CurrentUser) -> Response:
    repo = SavedUnitRepository(session)
    row = await repo.get_by(user_id=user.id, unit_id=unit_id)
    if row is not None:
        await session.delete(row)
        await session.commit()
    return Response(status_code=204)


@router.get("/me/saved-units", response_model=list[int])
async def my_saved_units(session: DbSession, user: CurrentUser) -> list[int]:
    rows = await SavedUnitRepository(session).for_user(user.id)
    return [r.unit_id for r in rows]
