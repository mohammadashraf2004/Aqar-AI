"""Gallery-image upload for projects and units (frontend spec §18, §42).

Images go to object storage; Postgres keeps only the key list. Not part of RAG.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from models.db_schemes.project import Project
from models.db_schemes.unit import Unit
from services.inventory.service import InventoryError, InventoryService
from storage.service import get_storage

_ALLOWED = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/avif": "avif"}
_MAX_MB = 8


class MediaService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.inventory = InventoryService(session)
        self.storage = get_storage()

    def _check(self, content: bytes, content_type: str | None) -> str:
        ext = _ALLOWED.get((content_type or "").lower())
        if ext is None:
            raise InventoryError(
                f"unsupported image type {content_type!r}; allowed: {sorted(_ALLOWED)}",
                status_code=422,
            )
        if len(content) > _MAX_MB * 1024 * 1024:
            raise InventoryError(f"image exceeds {_MAX_MB} MB", status_code=413)
        return ext

    async def add_project_image(
        self, developer_id: int, project_id: int, content: bytes, content_type: str | None
    ) -> list[str]:
        project = await self.inventory._owned_project(developer_id, project_id)
        ext = self._check(content, content_type)
        key = self.storage.make_key("images/projects", developer_id, project_id, ext=ext)
        self.storage.put_bytes(key, content, content_type)
        project.images = [*(project.images or []), key]
        await self.session.commit()
        return list(project.images)

    async def add_unit_image(
        self, developer_id: int, project_id: int, unit_id: int, content: bytes, content_type: str | None
    ) -> list[str]:
        await self.inventory._owned_project(developer_id, project_id)
        unit = await self.inventory.units.get(unit_id)
        if unit is None or unit.project_id != project_id:
            raise InventoryError("unit not found", status_code=404)
        ext = self._check(content, content_type)
        key = self.storage.make_key("images/units", developer_id, project_id, unit_id, ext=ext)
        self.storage.put_bytes(key, content, content_type)
        unit.images = [*(unit.images or []), key]
        await self.session.commit()
        return list(unit.images)

    async def remove_image(
        self, developer_id: int, project_id: int, key: str, *, unit_id: int | None = None
    ) -> list[str]:
        await self.inventory._owned_project(developer_id, project_id)
        if unit_id is not None:
            obj: Unit | Project | None = await self.inventory.units.get(unit_id)
            if obj is None or obj.project_id != project_id:
                raise InventoryError("unit not found", status_code=404)
        else:
            obj = await self.inventory.projects.get(project_id)
        if obj is None:
            raise InventoryError("not found", status_code=404)
        if key in (obj.images or []):
            obj.images = [k for k in obj.images if k != key]
            self.storage.delete(key)
            await self.session.commit()
        return list(obj.images or [])
