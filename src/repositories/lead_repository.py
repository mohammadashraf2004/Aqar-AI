from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from core.enums import LeadStatus
from models.db_schemes.lead import Lead, SavedUnit, Viewing
from models.db_schemes.project import Project
from models.db_schemes.unit import Unit
from repositories.base import BaseRepository


class LeadRepository(BaseRepository[Lead]):
    model = Lead

    async def get_full(self, lead_id: int) -> Lead | None:
        stmt = (
            select(Lead).where(Lead.id == lead_id).options(selectinload(Lead.viewings))
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def for_user(self, user_id: int) -> list[Lead]:
        stmt = (
            select(Lead)
            .where(Lead.user_id == user_id)
            .options(selectinload(Lead.viewings))
            .order_by(Lead.created_at.desc())
            .limit(100)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def for_developer(
        self, developer_id: int, *, status: LeadStatus | None = None, limit: int = 100, offset: int = 0
    ) -> list[Lead]:
        stmt = (
            select(Lead)
            .where(Lead.developer_id == developer_id)
            .options(selectinload(Lead.viewings))
            .order_by(Lead.lead_score.desc(), Lead.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if status is not None:
            stmt = stmt.where(Lead.status == status)
        return list((await self.session.execute(stmt)).scalars().all())


class ViewingRepository(BaseRepository[Viewing]):
    model = Viewing

    async def for_user(self, user_id: int, *, limit: int = 100) -> list[Viewing]:
        stmt = (
            select(Viewing)
            .where(Viewing.user_id == user_id)
            .order_by(Viewing.requested_at.desc())
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def for_developer(self, developer_id: int, *, limit: int = 100) -> list[Viewing]:
        stmt = (
            select(Viewing)
            .join(Unit, Viewing.unit_id == Unit.id)
            .join(Project, Unit.project_id == Project.id)
            .where(Project.developer_id == developer_id)
            .order_by(Viewing.requested_at.desc())
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars().all())


class SavedUnitRepository(BaseRepository[SavedUnit]):
    model = SavedUnit

    async def for_user(self, user_id: int) -> list[SavedUnit]:
        stmt = (
            select(SavedUnit)
            .where(SavedUnit.user_id == user_id)
            .options(selectinload(SavedUnit.user))
            .order_by(SavedUnit.created_at.desc())
        )
        return list((await self.session.execute(stmt)).scalars().all())
