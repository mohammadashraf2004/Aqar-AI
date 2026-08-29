"""Gallery-image upload for projects and units (frontend spec §18, §42).

Images go to object storage; Postgres keeps only the key list. Not part of RAG.

Uploads are untrusted (security spec §34): the declared ``Content-Type`` is
checked *and* the bytes must actually carry that format's signature, so
renaming ``payload.svg`` to ``photo.png`` does not get it stored and later
served back to a browser.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.files import FileValidationError, validate_upload
from models.db_schemes.project import Project
from models.db_schemes.unit import Unit
from services.inventory.service import InventoryError, InventoryService
from storage.service import get_storage

# Raster formats only. SVG is deliberately absent: it is an XML document that
# can carry script, and serving one from our own origin is stored XSS (§42).
ALLOWED_IMAGE_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/avif": "avif",
}


class MediaService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.inventory = InventoryService(session)
        self.storage = get_storage()

    def _check(self, content: bytes, content_type: str | None, filename: str | None = None) -> str:
        try:
            check = validate_upload(
                content,
                filename=filename,
                content_type=content_type,
                allowed=ALLOWED_IMAGE_TYPES,
                max_mb=get_settings().IMAGE_MAX_MB,
                label="image",
            )
        except FileValidationError as exc:
            raise InventoryError(str(exc), status_code=exc.status_code) from exc
        return check.extension

    async def add_project_image(
        self,
        developer_id: int,
        project_id: int,
        content: bytes,
        content_type: str | None,
        filename: str | None = None,
    ) -> list[str]:
        project = await self.inventory._owned_project(developer_id, project_id)
        ext = self._check(content, content_type, filename)
        key = self.storage.make_key("images/projects", developer_id, project_id, ext=ext)
        self.storage.put_bytes(key, content, content_type)
        project.images = [*(project.images or []), key]
        await self.session.commit()
        return list(project.images)

    async def add_unit_image(
        self,
        developer_id: int,
        project_id: int,
        unit_id: int,
        content: bytes,
        content_type: str | None,
        filename: str | None = None,
    ) -> list[str]:
        await self.inventory._owned_project(developer_id, project_id)
        unit = await self.inventory.units.get(unit_id)
        if unit is None or unit.project_id != project_id:
            raise InventoryError("unit not found", status_code=404)
        ext = self._check(content, content_type, filename)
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
