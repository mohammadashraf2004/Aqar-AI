from __future__ import annotations

from models.db_schemes.developer import Developer
from repositories.base import BaseRepository


class DeveloperRepository(BaseRepository[Developer]):
    model = Developer

    async def get_by_slug(self, slug: str) -> Developer | None:
        return await self.get_by(slug=slug)
