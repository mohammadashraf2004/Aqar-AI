from __future__ import annotations

from sqlalchemy import or_, select

from models.db_schemes.payment_plan import PaymentPlan
from repositories.base import BaseRepository


class PaymentPlanRepository(BaseRepository[PaymentPlan]):
    model = PaymentPlan

    async def for_unit(self, unit_id: int, project_id: int) -> list[PaymentPlan]:
        """Unit-specific plans plus the project-wide plans that apply to it."""
        stmt = select(PaymentPlan).where(
            PaymentPlan.project_id == project_id,
            or_(PaymentPlan.unit_id == unit_id, PaymentPlan.unit_id.is_(None)),
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def for_project(self, project_id: int) -> list[PaymentPlan]:
        return list(await self.list(project_id=project_id, limit=200))
