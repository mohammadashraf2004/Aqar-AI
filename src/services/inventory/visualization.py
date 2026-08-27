"""Unit 3D / floor-plan / virtual-tour management (spec §8).

Principle 6: the model file goes to object storage; Postgres only gets the
``unit_visualizations`` metadata row. Nothing here touches the RAG pipeline.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.enums import ModelFormat, VisualizationStatus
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

        fmt = (model_format or (filename.rsplit(".", 1)[-1] if "." in filename else "")).lower()
        if fmt not in s.MODEL_3D_ALLOWED_FORMATS:
            raise InventoryError(
                f"unsupported 3D format {fmt!r}; allowed: {s.MODEL_3D_ALLOWED_FORMATS}",
                status_code=422,
            )
        if len(content) > s.MODEL_3D_MAX_MB * 1024 * 1024:
            raise InventoryError(f"model exceeds {s.MODEL_3D_MAX_MB} MB", status_code=413)
        if fmt == "glb" and content[:4] != _GLB_MAGIC:
            raise InventoryError("file does not look like a binary glTF (.glb)", status_code=422)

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
        if floor_plan_url is not None:
            row.floor_plan_url = floor_plan_url
        if thumbnail_url is not None:
            row.thumbnail_url = thumbnail_url
        if virtual_tour_url is not None:
            row.virtual_tour_url = virtual_tour_url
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
