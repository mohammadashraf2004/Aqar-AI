from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from models.db_schemes.project import Phase, Project
from repositories.base import BaseRepository


class ProjectRepository(BaseRepository[Project]):
    model = Project

    async def get_full(self, project_id: int) -> Project | None:
        stmt = (
            select(Project)
            .where(Project.id == project_id)
            .options(selectinload(Project.phases), selectinload(Project.developer))
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def for_developer(
        self, developer_id: int, *, limit: int = 50, offset: int = 0
    ) -> list[Project]:
        stmt = (
            select(Project)
            .where(Project.developer_id == developer_id)
            .options(selectinload(Project.phases))
            .order_by(Project.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def belongs_to(self, project_id: int, developer_id: int) -> bool:
        row = await self.get_by(id=project_id, developer_id=developer_id)
        return row is not None


class PhaseRepository(BaseRepository[Phase]):
    model = Phase

    async def for_project(self, project_id: int) -> list[Phase]:
        return list(await self.list(project_id=project_id, limit=200))
