"""Developer portal — inventory management.

Every route is scoped to a developer the caller belongs to
(``current_developer_id``), which is the tenant boundary from security spec
§13: the path proposes a ``developer_id``, the dependency decides whether the
authenticated user may act for it, and the service layer re-checks ownership of
each project/unit underneath. Destructive operations additionally require
``DEVELOPER_ADMIN`` (§12, §24).

Every mutation writes an audit row (§57). Uploads are additionally rate limited,
because they are the most expensive thing a legitimate account can do (§21).
"""
from __future__ import annotations

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)

from api.dependencies.auth import (
    CurrentUser,
    DbSession,
    current_developer_admin_id,
    current_developer_id,
)
from core import audit
from core.config import get_settings
from core.enums import DocumentType, DocumentVisibility, Language, LeadStatus
from core.ratelimit import rate_limit
from repositories.project_repository import ProjectRepository
from repositories.unit_repository import UnitRepository
from schemas.document import DocumentOut
from schemas.inventory import ImportReport
from schemas.lead import LeadOut, LeadStatusUpdate, ViewingOut
from schemas.payment_plan import PaymentPlanCreate, PaymentPlanOut
from schemas.project import PhaseCreate, PhaseOut, ProjectCreate, ProjectOut, ProjectUpdate
from schemas.unit import UnitCreate, UnitOut, UnitUpdate
from schemas.visualization import VisualizationLinks, VisualizationOut
from services.inventory.importer import InventoryImporter
from services.inventory.service import InventoryError, InventoryService
from services.leads.service import LeadService

router = APIRouter(
    prefix="/developer/{developer_id}",
    tags=["developer"],
    dependencies=[Depends(rate_limit("developer", "RATE_LIMIT_AUTHENTICATED"))],
)

DevId = Annotated[int, Depends(current_developer_id)]
DevAdminId = Annotated[int, Depends(current_developer_admin_id)]
UploadLimit = Depends(rate_limit("upload", "RATE_LIMIT_UPLOAD"))


def _svc(session) -> InventoryService:
    return InventoryService(session)


def _raise(exc: InventoryError):
    raise HTTPException(exc.status_code, str(exc)) from exc


async def _read_upload(file: UploadFile, max_mb: int, label: str) -> bytes:
    """Read an upload in bounded chunks (§35, §69).

    ``UploadFile.read()`` with no argument pulls the whole body into memory.
    The global body-size middleware already caps the request, but a per-endpoint
    ceiling is what stops an 80 MB 3D allowance from being spent on a document,
    and reading incrementally means an oversized file is refused rather than
    buffered first.
    """
    limit = max_mb * 1024 * 1024
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise HTTPException(413, f"{label} exceeds {max_mb} MB")
        chunks.append(chunk)
    if total == 0:
        raise HTTPException(422, f"{label} is empty")
    return b"".join(chunks)


# ── projects ───────────────────────────────────────────────────
@router.get("/projects", response_model=list[ProjectOut])
async def list_projects(developer_id: DevId, session: DbSession) -> list[ProjectOut]:
    rows = await ProjectRepository(session).for_developer(developer_id)
    return [ProjectOut.model_validate(p) for p in rows]


@router.post("/projects", response_model=ProjectOut, status_code=201)
async def create_project(
    developer_id: DevId,
    data: ProjectCreate,
    session: DbSession,
    request: Request,
    user: CurrentUser,
) -> ProjectOut:
    try:
        project = await _svc(session).create_project(developer_id, data)
    except InventoryError as exc:
        _raise(exc)
    await audit.record(
        audit.DEVELOPER_CREATED_PROJECT, developer_id=developer_id,
        resource_type="project", resource_id=project.id, request=request,
        **audit.actor_fields(user),
    )
    return ProjectOut.model_validate(project)


@router.patch("/projects/{project_id}", response_model=ProjectOut)
async def update_project(
    developer_id: DevId,
    project_id: int,
    data: ProjectUpdate,
    session: DbSession,
    request: Request,
    user: CurrentUser,
) -> ProjectOut:
    try:
        project = await _svc(session).update_project(developer_id, project_id, data)
    except InventoryError as exc:
        _raise(exc)
    await audit.record(
        audit.DEVELOPER_UPDATED_PROJECT, developer_id=developer_id,
        resource_type="project", resource_id=project_id, request=request,
        fields=sorted(data.model_dump(exclude_unset=True)), **audit.actor_fields(user),
    )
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
    developer_id: DevId,
    project_id: int,
    data: UnitCreate,
    session: DbSession,
    request: Request,
    user: CurrentUser,
) -> UnitOut:
    try:
        unit = await _svc(session).create_unit(developer_id, project_id, data)
    except InventoryError as exc:
        _raise(exc)
    await audit.record(
        audit.DEVELOPER_CREATED_UNIT, developer_id=developer_id,
        resource_type="unit", resource_id=unit.id, request=request,
        project_id=project_id, **audit.actor_fields(user),
    )
    return UnitOut.model_validate(unit)


@router.patch("/projects/{project_id}/units/{unit_id}", response_model=UnitOut)
async def update_unit(
    developer_id: DevId,
    project_id: int,
    unit_id: int,
    data: UnitUpdate,
    session: DbSession,
    request: Request,
    user: CurrentUser,
) -> UnitOut:
    """Price and availability changes are audited — the database is the sole
    authority for both, so every change to them needs an owner (§57, §73)."""
    try:
        unit = await _svc(session).update_unit(developer_id, project_id, unit_id, data)
    except InventoryError as exc:
        _raise(exc)
    await audit.record(
        audit.DEVELOPER_UPDATED_UNIT, developer_id=developer_id,
        resource_type="unit", resource_id=unit_id, request=request,
        project_id=project_id, fields=sorted(data.model_dump(exclude_unset=True)),
        **audit.actor_fields(user),
    )
    return UnitOut.model_validate(unit)


@router.delete("/projects/{project_id}/units/{unit_id}", status_code=204)
async def delete_unit(
    developer_id: DevAdminId,
    project_id: int,
    unit_id: int,
    session: DbSession,
    request: Request,
    user: CurrentUser,
) -> Response:
    """Destructive: developer admins (and platform admins) only (§12, §24)."""
    try:
        await _svc(session).delete_unit(developer_id, project_id, unit_id)
    except InventoryError as exc:
        _raise(exc)
    await audit.record(
        audit.DEVELOPER_DELETED_UNIT, developer_id=developer_id,
        resource_type="unit", resource_id=unit_id, request=request,
        project_id=project_id, **audit.actor_fields(user),
    )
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
@router.post(
    "/projects/{project_id}/inventory/import",
    response_model=ImportReport,
    dependencies=[UploadLimit],
)
async def import_inventory(
    developer_id: DevId,
    project_id: int,
    session: DbSession,
    request: Request,
    user: CurrentUser,
    file: UploadFile,
    dry_run: bool = Query(True, description="preview only; set false to apply"),
) -> ImportReport:
    """Bulk inventory import (§72, §84).

    Size, row, column and time limits live in the importer; a dry run writes
    nothing, and a committed run is one transaction that rolls back whole.
    """
    import asyncio

    content = await _read_upload(file, get_settings().IMPORT_MAX_MB, "spreadsheet")
    try:
        report = await InventoryImporter(session).run(
            developer_id, project_id, content, file.filename or "upload.csv", dry_run=dry_run
        )
    except asyncio.TimeoutError as exc:
        raise HTTPException(
            408, "import took too long — split the sheet and try again"
        ) from exc
    except InventoryError as exc:
        _raise(exc)
    if not dry_run:
        await audit.record(
            audit.DEVELOPER_IMPORTED_INVENTORY, developer_id=developer_id,
            resource_type="project", resource_id=project_id, request=request,
            rows=report.total, imported=report.imported, updated=report.updated,
            invalid=report.invalid, **audit.actor_fields(user),
        )
    return report


# ── documents (RAG ingestion) ─────────────────────────────────
def _ingestion(request: Request, session):
    from services.knowledge.ingest import DocumentIngestionService

    if not hasattr(request.app, "embedding_client") or not hasattr(request.app, "vectordb_client"):
        raise HTTPException(503, "knowledge subsystem not initialised")
    return DocumentIngestionService(
        session,
        embedding_client=request.app.embedding_client,
        vectordb_client=request.app.vectordb_client,
    )


@router.post(
    "/projects/{project_id}/documents",
    response_model=DocumentOut,
    status_code=201,
    dependencies=[UploadLimit],
)
async def upload_document(
    developer_id: DevId,
    project_id: int,
    request: Request,
    session: DbSession,
    user: CurrentUser,
    file: UploadFile,
    title: str | None = Form(default=None, max_length=400),
    document_type: DocumentType = Form(default=DocumentType.OTHER),
    language: Language | None = Form(default=None),
    visibility: DocumentVisibility | None = Form(default=None),
) -> DocumentOut:
    """Ingest a document into the project knowledge base.

    ``visibility`` decides who the resulting chunks may be retrieved for
    (§28). Left unset it is derived from ``document_type`` — brochures and FAQs
    public, price lists tenant-only, contracts private — so a developer has to
    opt *in* to exposing something sensitive rather than opt out.
    """
    from services.inventory.service import InventoryService
    from services.knowledge.ingest import IngestError

    try:
        await InventoryService(session)._owned_project(developer_id, project_id)
    except InventoryError as exc:
        _raise(exc)
    content = await _read_upload(file, get_settings().DOC_MAX_MB, "document")
    try:
        doc = await _ingestion(request, session).ingest(
            developer_id=developer_id,
            project_id=project_id,
            title=title or (file.filename or "document"),
            document_type=document_type,
            language=language,
            visibility=visibility,
            content=content,
            filename=file.filename or "document.txt",
            content_type=file.content_type,
        )
    except IngestError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    await audit.record(
        audit.DEVELOPER_UPLOADED_DOCUMENT, developer_id=developer_id,
        resource_type="document", resource_id=doc.id, request=request,
        project_id=project_id, document_type=document_type.value,
        visibility=doc.visibility.value, bytes=len(content),
        **audit.actor_fields(user),
    )
    return DocumentOut.model_validate(doc)


@router.get("/projects/{project_id}/documents", response_model=list[DocumentOut])
async def list_documents(
    developer_id: DevId, project_id: int, session: DbSession
) -> list[DocumentOut]:
    from repositories.knowledge_base_repository import (
        DocumentRepository,
        KnowledgeBaseRepository,
    )
    from services.inventory.service import InventoryService

    try:
        await InventoryService(session)._owned_project(developer_id, project_id)
    except InventoryError as exc:
        _raise(exc)
    kb = await KnowledgeBaseRepository(session).for_project(project_id)
    if kb is None:
        return []
    docs = await DocumentRepository(session).for_kb(kb.id)
    return [DocumentOut.model_validate(d) for d in docs]


@router.delete("/projects/{project_id}/documents/{document_id}", status_code=204)
async def delete_document(
    developer_id: DevAdminId,
    project_id: int,
    document_id: int,
    request: Request,
    session: DbSession,
    user: CurrentUser,
) -> Response:
    from repositories.knowledge_base_repository import DocumentRepository
    from services.inventory.service import InventoryService

    try:
        await InventoryService(session)._owned_project(developer_id, project_id)
    except InventoryError as exc:
        _raise(exc)
    doc = await DocumentRepository(session).get(document_id)
    if doc is None or doc.project_id != project_id:
        raise HTTPException(404, "document not found")
    await _ingestion(request, session).delete(document_id)
    await audit.record(
        audit.DEVELOPER_DELETED_DOCUMENT, developer_id=developer_id,
        resource_type="document", resource_id=document_id, request=request,
        project_id=project_id, **audit.actor_fields(user),
    )
    return Response(status_code=204)


# ── 3D / visualization ────────────────────────────────────────
def _viz_service(session):
    from services.inventory.visualization import VisualizationService

    return VisualizationService(session)


def _viz_out(row, svc) -> VisualizationOut:
    return VisualizationOut(
        unit_id=row.unit_id,
        has_3d=row.has_3d,
        model_format=row.model_format,
        model_url=svc.model_url(row),
        floor_plan_url=row.floor_plan_url,
        thumbnail_url=row.thumbnail_url,
        virtual_tour_url=row.virtual_tour_url,
        visualization_status=row.visualization_status,
    )


@router.post(
    "/projects/{project_id}/units/{unit_id}/visualization/model",
    response_model=VisualizationOut,
    status_code=201,
    dependencies=[UploadLimit],
)
async def upload_unit_model(
    developer_id: DevId,
    project_id: int,
    unit_id: int,
    session: DbSession,
    request: Request,
    user: CurrentUser,
    file: UploadFile,
) -> VisualizationOut:
    svc = _viz_service(session)
    content = await _read_upload(file, get_settings().MODEL_3D_MAX_MB, "3D model")
    try:
        row = await svc.set_model(
            developer_id=developer_id, project_id=project_id, unit_id=unit_id,
            content=content, filename=file.filename or "model.glb",
        )
    except InventoryError as exc:
        _raise(exc)
    await audit.record(
        audit.DEVELOPER_UPLOADED_3D, developer_id=developer_id,
        resource_type="unit_visualization", resource_id=unit_id, request=request,
        project_id=project_id, bytes=len(content), **audit.actor_fields(user),
    )
    return _viz_out(row, svc)


@router.patch(
    "/projects/{project_id}/units/{unit_id}/visualization",
    response_model=VisualizationOut,
)
async def set_unit_visualization_links(
    developer_id: DevId,
    project_id: int,
    unit_id: int,
    body: VisualizationLinks,
    session: DbSession,
) -> VisualizationOut:
    svc = _viz_service(session)
    try:
        row = await svc.set_links(
            developer_id=developer_id, project_id=project_id, unit_id=unit_id,
            floor_plan_url=body.floor_plan_url, thumbnail_url=body.thumbnail_url,
            virtual_tour_url=body.virtual_tour_url,
        )
    except InventoryError as exc:
        _raise(exc)
    return _viz_out(row, svc)


@router.delete(
    "/projects/{project_id}/units/{unit_id}/visualization", status_code=204
)
async def delete_unit_visualization(
    developer_id: DevAdminId,
    project_id: int,
    unit_id: int,
    session: DbSession,
    request: Request,
    user: CurrentUser,
) -> Response:
    svc = _viz_service(session)
    try:
        await svc.delete(developer_id=developer_id, project_id=project_id, unit_id=unit_id)
    except InventoryError as exc:
        _raise(exc)
    await audit.record(
        audit.DEVELOPER_DELETED_3D, developer_id=developer_id,
        resource_type="unit_visualization", resource_id=unit_id, request=request,
        project_id=project_id, **audit.actor_fields(user),
    )
    return Response(status_code=204)


# ── lead inbox (spec §23) ─────────────────────────────────────
@router.get("/leads", response_model=list[LeadOut])
async def developer_leads(
    developer_id: DevId,
    session: DbSession,
    status: LeadStatus | None = None,
    limit: int = Query(100, le=500),
    offset: int = 0,
) -> list[LeadOut]:
    from repositories.lead_repository import LeadRepository

    rows = await LeadRepository(session).for_developer(
        developer_id, status=status, limit=limit, offset=offset
    )
    return [LeadOut.model_validate(x) for x in rows]


@router.get("/leads/{lead_id}", response_model=LeadOut)
async def developer_lead_detail(
    developer_id: DevId,
    lead_id: int,
    session: DbSession,
    request: Request,
    user: CurrentUser,
) -> LeadOut:
    """Leads carry a buyer's contact details, so *reads* are audited too (§81)."""
    from repositories.lead_repository import LeadRepository

    lead = await LeadRepository(session).get_full(lead_id)
    if lead is None or lead.developer_id != developer_id:
        # 404 for another tenant's lead — never confirm that the id exists.
        raise HTTPException(404, "lead not found")
    await audit.record(
        audit.DEVELOPER_ACCESSED_LEAD, developer_id=developer_id,
        resource_type="lead", resource_id=lead_id, request=request,
        **audit.actor_fields(user),
    )
    return LeadOut.model_validate(lead)


@router.patch("/leads/{lead_id}", response_model=LeadOut)
async def developer_update_lead(
    developer_id: DevId,
    lead_id: int,
    body: LeadStatusUpdate,
    session: DbSession,
    request: Request,
    user: CurrentUser,
) -> LeadOut:
    from repositories.lead_repository import LeadRepository

    lead = await LeadRepository(session).get(lead_id)
    if lead is None or lead.developer_id != developer_id:
        raise HTTPException(404, "lead not found")
    updated = await LeadService(session).update_lead(
        lead_id, status=body.status, notes=body.notes
    )
    await audit.record(
        audit.DEVELOPER_UPDATED_LEAD, developer_id=developer_id,
        resource_type="lead", resource_id=lead_id, request=request,
        status=body.status.value if body.status else None, **audit.actor_fields(user),
    )
    full = await LeadRepository(session).get_full(updated.id)
    return LeadOut.model_validate(full)


@router.get("/viewings", response_model=list[ViewingOut])
async def developer_viewings(
    developer_id: DevId, session: DbSession, limit: int = Query(100, le=500)
) -> list[ViewingOut]:
    from repositories.lead_repository import ViewingRepository

    rows = await ViewingRepository(session).for_developer(developer_id, limit=limit)
    return [ViewingOut.model_validate(v) for v in rows]


# ── analytics (frontend spec §39, §51) ────────────────────────
@router.get("/analytics")
async def developer_analytics_route(developer_id: DevId, session: DbSession) -> dict:
    from services.developer.analytics import developer_analytics

    return await developer_analytics(session, developer_id)


# ── gallery images (frontend spec §18, §42) ───────────────────
def _media(session):
    from services.inventory.media import MediaService

    return MediaService(session)


@router.post(
    "/projects/{project_id}/images",
    response_model=list[str],
    status_code=201,
    dependencies=[UploadLimit],
)
async def add_project_image(
    developer_id: DevId,
    project_id: int,
    session: DbSession,
    request: Request,
    user: CurrentUser,
    file: UploadFile,
) -> list[str]:
    content = await _read_upload(file, get_settings().IMAGE_MAX_MB, "image")
    try:
        keys = await _media(session).add_project_image(
            developer_id, project_id, content, file.content_type, file.filename
        )
    except InventoryError as exc:
        _raise(exc)
    await audit.record(
        audit.DEVELOPER_UPLOADED_IMAGE, developer_id=developer_id,
        resource_type="project", resource_id=project_id, request=request,
        bytes=len(content), **audit.actor_fields(user),
    )
    return keys


@router.delete("/projects/{project_id}/images", response_model=list[str])
async def remove_project_image(
    developer_id: DevId, project_id: int, key: str, session: DbSession
) -> list[str]:
    try:
        return await _media(session).remove_image(developer_id, project_id, key)
    except InventoryError as exc:
        _raise(exc)


@router.post(
    "/projects/{project_id}/units/{unit_id}/images",
    response_model=list[str],
    status_code=201,
    dependencies=[UploadLimit],
)
async def add_unit_image(
    developer_id: DevId,
    project_id: int,
    unit_id: int,
    session: DbSession,
    request: Request,
    user: CurrentUser,
    file: UploadFile,
) -> list[str]:
    content = await _read_upload(file, get_settings().IMAGE_MAX_MB, "image")
    try:
        keys = await _media(session).add_unit_image(
            developer_id, project_id, unit_id, content, file.content_type, file.filename
        )
    except InventoryError as exc:
        _raise(exc)
    await audit.record(
        audit.DEVELOPER_UPLOADED_IMAGE, developer_id=developer_id,
        resource_type="unit", resource_id=unit_id, request=request,
        project_id=project_id, bytes=len(content), **audit.actor_fields(user),
    )
    return keys


@router.delete(
    "/projects/{project_id}/units/{unit_id}/images", response_model=list[str]
)
async def remove_unit_image(
    developer_id: DevId,
    project_id: int,
    unit_id: int,
    key: str,
    session: DbSession,
) -> list[str]:
    try:
        return await _media(session).remove_image(
            developer_id, project_id, key, unit_id=unit_id
        )
    except InventoryError as exc:
        _raise(exc)
