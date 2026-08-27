"""Developer portal — inventory management. All routes are scoped to a developer
the caller belongs to (``current_developer_id``)."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile

from api.dependencies.auth import DbSession, current_developer_id
from repositories.project_repository import ProjectRepository
from repositories.unit_repository import UnitRepository
from schemas.inventory import ImportReport
from schemas.payment_plan import PaymentPlanCreate, PaymentPlanOut
from schemas.project import PhaseCreate, PhaseOut, ProjectCreate, ProjectOut, ProjectUpdate
from schemas.unit import UnitCreate, UnitOut, UnitUpdate
from services.inventory.importer import InventoryImporter
from services.inventory.service import InventoryError, InventoryService

router = APIRouter(prefix="/developer/{developer_id}", tags=["developer"])

DevId = Annotated[int, Depends(current_developer_id)]


def _svc(session) -> InventoryService:
    return InventoryService(session)


def _raise(exc: InventoryError):
    raise HTTPException(exc.status_code, str(exc)) from exc


# ── projects ───────────────────────────────────────────────────
@router.get("/projects", response_model=list[ProjectOut])
async def list_projects(developer_id: DevId, session: DbSession) -> list[ProjectOut]:
    rows = await ProjectRepository(session).for_developer(developer_id)
    return [ProjectOut.model_validate(p) for p in rows]


@router.post("/projects", response_model=ProjectOut, status_code=201)
async def create_project(
    developer_id: DevId, data: ProjectCreate, session: DbSession
) -> ProjectOut:
    try:
        project = await _svc(session).create_project(developer_id, data)
    except InventoryError as exc:
        _raise(exc)
    return ProjectOut.model_validate(project)


@router.patch("/projects/{project_id}", response_model=ProjectOut)
async def update_project(
    developer_id: DevId, project_id: int, data: ProjectUpdate, session: DbSession
) -> ProjectOut:
    try:
        project = await _svc(session).update_project(developer_id, project_id, data)
    except InventoryError as exc:
        _raise(exc)
    return ProjectOut.model_validate(project)


@router.post("/projects/{project_id}/phases", response_model=PhaseOut, status_code=201)
async def create_phase(
    developer_id: DevId, project_id: int, data: PhaseCreate, session: DbSession
) -> PhaseOut:
    try:
        phase = await _svc(session).create_phase(developer_id, project_id, data)
    except InventoryError as exc:
        _raise(exc)
    return PhaseOut.model_validate(phase)


# ── units ──────────────────────────────────────────────────────
@router.get("/projects/{project_id}/units", response_model=list[UnitOut])
async def list_units(
    developer_id: DevId,
    project_id: int,
    session: DbSession,
    limit: int = Query(100, le=500),
    offset: int = 0,
) -> list[UnitOut]:
    try:
        await _svc(session)._owned_project(developer_id, project_id)
    except InventoryError as exc:
        _raise(exc)
    rows = await UnitRepository(session).for_project(project_id, limit=limit, offset=offset)
    return [UnitOut.model_validate(u) for u in rows]


@router.post("/projects/{project_id}/units", response_model=UnitOut, status_code=201)
async def create_unit(
    developer_id: DevId, project_id: int, data: UnitCreate, session: DbSession
) -> UnitOut:
    try:
        unit = await _svc(session).create_unit(developer_id, project_id, data)
    except InventoryError as exc:
        _raise(exc)
    return UnitOut.model_validate(unit)


@router.patch("/projects/{project_id}/units/{unit_id}", response_model=UnitOut)
async def update_unit(
    developer_id: DevId,
    project_id: int,
    unit_id: int,
    data: UnitUpdate,
    session: DbSession,
) -> UnitOut:
    try:
        unit = await _svc(session).update_unit(developer_id, project_id, unit_id, data)
    except InventoryError as exc:
        _raise(exc)
    return UnitOut.model_validate(unit)


@router.delete("/projects/{project_id}/units/{unit_id}", status_code=204)
async def delete_unit(
    developer_id: DevId, project_id: int, unit_id: int, session: DbSession
) -> Response:
    try:
        await _svc(session).delete_unit(developer_id, project_id, unit_id)
    except InventoryError as exc:
        _raise(exc)
    return Response(status_code=204)


# ── payment plans ──────────────────────────────────────────────
@router.post(
    "/projects/{project_id}/payment-plans", response_model=PaymentPlanOut, status_code=201
)
async def create_payment_plan(
    developer_id: DevId, project_id: int, data: PaymentPlanCreate, session: DbSession
) -> PaymentPlanOut:
    try:
        plan = await _svc(session).create_payment_plan(developer_id, project_id, data)
    except InventoryError as exc:
        _raise(exc)
    return PaymentPlanOut.model_validate(plan)


# ── Excel/CSV import ───────────────────────────────────────────
@router.post("/projects/{project_id}/inventory/import", response_model=ImportReport)
async def import_inventory(
    developer_id: DevId,
    project_id: int,
    session: DbSession,
    file: UploadFile,
    dry_run: bool = Query(True, description="preview only; set false to apply"),
) -> ImportReport:
    content = await file.read()
    try:
        return await InventoryImporter(session).run(
            developer_id, project_id, content, file.filename or "upload.csv", dry_run=dry_run
        )
    except InventoryError as exc:
        _raise(exc)
