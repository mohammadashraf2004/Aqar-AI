"""Unit 3D / floor-plan / virtual-tour management (spec §8).

Principle 6: the model file goes to object storage; Postgres only gets the
``unit_visualizations`` metadata row. Nothing here touches the RAG pipeline.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.enums import ModelFormat, VisualizationStatus
from core.files import FileValidationError, file_extension, looks_like_archive, safe_filename
from core.urls import UrlValidationError, validate_stored_url
from models.db_schemes.unit import UnitVisualization
from repositories.unit_repository import UnitVisualizationRepository
from services.inventory.service import InventoryError, InventoryService
from storage.service import get_storage

_GLB_MAGIC = b"glTF"


class VisualizationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.inventory = InventoryService(session)
        self.viz = UnitVisualizationRepository(session)
        self.storage = get_storage()

    async def _row(self, unit_id: int) -> UnitVisualization:
        row = await self.viz.for_unit(unit_id)
        if row is None:
            row = UnitVisualization(unit_id=unit_id)
            self.session.add(row)
            await self.session.flush()
        return row

    async def set_model(
        self,
        *,
        developer_id: int,
        project_id: int,
        unit_id: int,
        content: bytes,
        filename: str,
        model_format: str | None = None,
    ) -> UnitVisualization:
        s = get_settings()
        unit = await self.inventory.units.get(unit_id)
        if unit is None or unit.project_id != project_id:
            raise InventoryError("unit not found", status_code=404)
        await self.inventory._owned_project(developer_id, project_id)

        # 3D assets are untrusted binaries (§38): format allowlist, size cap,
        # magic-byte check, and no archive smuggled in under a .gltf name.
        filename = safe_filename(filename, fallback="model.glb")
        fmt = (model_format or file_extension(filename)).lower()
        if fmt not in s.MODEL_3D_ALLOWED_FORMATS:
            raise InventoryError(
                f"unsupported 3D format {fmt!r}; allowed: {s.MODEL_3D_ALLOWED_FORMATS}",
                status_code=422,
            )
        if not content:
            raise InventoryError("model file is empty", status_code=422)
        if len(content) > s.MODEL_3D_MAX_MB * 1024 * 1024:
            raise InventoryError(f"model exceeds {s.MODEL_3D_MAX_MB} MB", status_code=413)
        if looks_like_archive(content):
            raise InventoryError("archives are not accepted as a 3D model", status_code=422)
        if fmt == "glb" and content[:4] != _GLB_MAGIC:
            raise InventoryError("file does not look like a binary glTF (.glb)", status_code=422)
        if fmt == "gltf":
            # .gltf is JSON and may reference external resources by URI. We
            # store and serve it verbatim, so validate the envelope here and
            # keep any conversion work out of the API process (§38).
            try:
                _validate_gltf_json(content)
            except FileValidationError as exc:
                raise InventoryError(str(exc), status_code=exc.status_code) from exc

        key = self.storage.make_key("models3d", developer_id, project_id, unit_id, ext=fmt)
        self.storage.put_bytes(key, content, "model/gltf-binary" if fmt == "glb" else "model/gltf+json")

        row = await self._row(unit_id)
        if row.object_key and row.object_key != key:
            self.storage.delete(row.object_key)
        row.object_key = key
        row.model_format = ModelFormat(fmt)
        row.has_3d = True
        row.visualization_status = VisualizationStatus.AVAILABLE
        await self.session.commit()
        await self.session.refresh(row)
        return row

    async def set_links(
        self,
        *,
        developer_id: int,
        project_id: int,
        unit_id: int,
        floor_plan_url: str | None = None,
        thumbnail_url: str | None = None,
        virtual_tour_url: str | None = None,
    ) -> UnitVisualization:
        unit = await self.inventory.units.get(unit_id)
        if unit is None or unit.project_id != project_id:
            raise InventoryError("unit not found", status_code=404)
        await self.inventory._owned_project(developer_id, project_id)
        row = await self._row(unit_id)
        # Stored links are rendered by mobile and portal clients later, so a
        # javascript:/data: URL here is stored XSS. Validated at the boundary
        # rather than trusting whatever the portal sent (§33, §42).
        try:
            if floor_plan_url is not None:
                row.floor_plan_url = validate_stored_url(floor_plan_url, field="floor_plan_url")
            if thumbnail_url is not None:
                row.thumbnail_url = validate_stored_url(thumbnail_url, field="thumbnail_url")
            if virtual_tour_url is not None:
                row.virtual_tour_url = validate_stored_url(
                    virtual_tour_url, field="virtual_tour_url"
                )
        except UrlValidationError as exc:
            raise InventoryError(str(exc), status_code=422) from exc
        if row.visualization_status == VisualizationStatus.UNAVAILABLE and any(
            [row.floor_plan_url, row.virtual_tour_url, row.has_3d]
        ):
            row.visualization_status = VisualizationStatus.AVAILABLE
        await self.session.commit()
        await self.session.refresh(row)
        return row

    async def delete(self, *, developer_id: int, project_id: int, unit_id: int) -> None:
        unit = await self.inventory.units.get(unit_id)
        if unit is None or unit.project_id != project_id:
            raise InventoryError("unit not found", status_code=404)
        await self.inventory._owned_project(developer_id, project_id)
        row = await self.viz.for_unit(unit_id)
        if row is None:
            return
        if row.object_key:
            self.storage.delete(row.object_key)
        await self.session.delete(row)
        await self.session.commit()

    def model_url(self, row: UnitVisualization) -> str | None:
        return self.storage.public_url(row.object_key) if row.object_key else None


def _validate_gltf_json(content: bytes) -> None:
    """Structural check on a text glTF payload (§38).

    Confirms it parses as JSON with a glTF ``asset`` block, and refuses
    external resource URIs that are not relative paths, https, or an inline
    ``data:`` buffer — a ``file://`` or ``http://127.0.0.1`` URI in a
    ``buffers``/``images`` entry is an SSRF primitive aimed at whatever client
    or converter later loads the model.
    """
    import json

    try:
        doc = json.loads(content.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FileValidationError("file is not valid glTF JSON") from exc
    if not isinstance(doc, dict) or "asset" not in doc:
        raise FileValidationError("file is not valid glTF JSON")

    for section in ("buffers", "images"):
        for entry in doc.get(section) or []:
            uri = (entry or {}).get("uri")
            if not isinstance(uri, str) or not uri:
                continue
            if uri.startswith("data:application/octet-stream") or uri.startswith("data:image/"):
                continue
            if "://" not in uri and not uri.startswith("data:"):
                # Relative sibling reference; harmless as long as it does not
                # try to climb out of its own directory.
                if ".." in uri or uri.startswith("/"):
                    raise FileValidationError(
                        f"glTF {section} reference {uri[:60]!r} is not allowed"
                    )
                continue
            try:
                validate_stored_url(uri, field=f"{section}.uri")
            except UrlValidationError:
                raise FileValidationError(
                    f"glTF {section} reference {uri[:60]!r} is not allowed"
                ) from None
