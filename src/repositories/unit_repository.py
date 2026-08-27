from __future__ import annotations

from collections.abc import Iterable, Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from core.enums import UnitStatus
from models.db_schemes.project import Project
from models.db_schemes.unit import Unit, UnitVisualization
from repositories.base import BaseRepository


class UnitRepository(BaseRepository[Unit]):
    model = Unit

    async def get_full(self, unit_id: int) -> Unit | None:
        stmt = (
            select(Unit)
            .where(Unit.id == unit_id)
            .options(
                selectinload(Unit.visualization),
                selectinload(Unit.payment_plans),
                selectinload(Unit.project),
                selectinload(Unit.phase),
            )
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def by_number(self, project_id: int, unit_number: str) -> Unit | None:
        return await self.get_by(project_id=project_id, unit_number=unit_number)

    async def get_many_full(self, ids: Sequence[int]) -> list[Unit]:
        if not ids:
            return []
        stmt = (
            select(Unit)
            .where(Unit.id.in_(list(ids)))
            .options(
                selectinload(Unit.visualization),
                selectinload(Unit.payment_plans),
                selectinload(Unit.project).selectinload(Project.developer),
            )
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def existing_numbers(self, project_id: int, numbers: Iterable[str]) -> set[str]:
        numbers = list(numbers)
        if not numbers:
            return set()
        stmt = select(Unit.unit_number).where(
            Unit.project_id == project_id, Unit.unit_number.in_(numbers)
        )
        return set((await self.session.execute(stmt)).scalars().all())

    async def for_project(
        self, project_id: int, *, status: UnitStatus | None = None, limit: int = 100, offset: int = 0
    ) -> Sequence[Unit]:
        stmt = select(Unit).where(Unit.project_id == project_id)
        if status is not None:
            stmt = stmt.where(Unit.status == status)
        stmt = (
            stmt.options(selectinload(Unit.visualization))
            .order_by(Unit.unit_number)
            .limit(limit)
            .offset(offset)
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def count_for_project(self, project_id: int) -> int:
        return int(
            (
                await self.session.execute(
                    select(func.count()).select_from(Unit).where(Unit.project_id == project_id)
                )
            ).scalar_one()
        )


class UnitVisualizationRepository(BaseRepository[UnitVisualization]):
    model = UnitVisualization

    async def for_unit(self, unit_id: int) -> UnitVisualization | None:
        return await self.get_by(unit_id=unit_id)
