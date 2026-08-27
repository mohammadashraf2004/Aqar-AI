"""Public catalog reads. Structured search lands in Phase 3."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Response

from api.dependencies.auth import DbSession
from core.enums import UnitStatus
from repositories.developer_repository import DeveloperRepository
from repositories.project_repository import ProjectRepository
from repositories.unit_repository import UnitRepository
from schemas.developer import DeveloperOut
from schemas.project import ProjectOut
from schemas.unit import UnitDetailOut, UnitOut

router = APIRouter(tags=["catalog"])


@router.get("/developers/{developer_id}", response_model=DeveloperOut)
async def get_developer(developer_id: int, session: DbSession) -> DeveloperOut:
    dev = await DeveloperRepository(session).get(developer_id)
    if dev is None:
        raise HTTPException(404, "developer not found")
    return DeveloperOut.model_validate(dev)


@router.get("/projects/{project_id}", response_model=ProjectOut)
async def get_project(project_id: int, session: DbSession) -> ProjectOut:
    project = await ProjectRepository(session).get_full(project_id)
    if project is None:
        raise HTTPException(404, "project not found")
    return ProjectOut.model_validate(project)


@router.get("/projects/{project_id}/units", response_model=list[UnitOut])
async def list_project_units(
    project_id: int,
    session: DbSession,
    status: UnitStatus | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
) -> list[UnitOut]:
    if await ProjectRepository(session).get(project_id) is None:
        raise HTTPException(404, "project not found")
    units = await UnitRepository(session).for_project(
        project_id, status=status, limit=limit, offset=offset
    )
    return [UnitOut.model_validate(u) for u in units]


@router.get("/units/{unit_id}", response_model=UnitDetailOut)
async def get_unit(unit_id: int, session: DbSession) -> UnitDetailOut:
    unit = await UnitRepository(session).get_full(unit_id)
    if unit is None:
        raise HTTPException(404, "unit not found")
    return UnitDetailOut.model_validate(unit)


@router.get("/_local-storage/{key:path}", include_in_schema=False)
async def local_storage(key: str) -> Response:
    """Serve files from the local-filesystem storage backend (dev only).
    With S3/MinIO configured, public_url() returns real presigned URLs and this
    route is never hit."""
    import mimetypes

    from storage.service import get_storage

    storage = get_storage()
    if storage.is_s3 or not storage.exists(key):
        raise HTTPException(404, "not found")
    ctype = mimetypes.guess_type(key)[0] or "application/octet-stream"
    return Response(storage.get_bytes(key), media_type=ctype)
