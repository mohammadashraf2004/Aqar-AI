"""Developer inventory: manual CRUD for projects / phases / units / payment plans,
plus inventory-verification bookkeeping (report §7).

All writes are scoped to a developer: every call checks the target project
belongs to ``developer_id`` before touching anything.
"""
from __future__ import annotations

import datetime as _dt

from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from core.enums import VerificationSource
from core.money import egp_to_piastres
from models.db_schemes.payment_plan import PaymentPlan
from models.db_schemes.project import Phase, Project
from models.db_schemes.unit import Unit
from repositories.payment_plan_repository import PaymentPlanRepository
from repositories.project_repository import PhaseRepository, ProjectRepository
from repositories.unit_repository import UnitRepository, UnitVisualizationRepository
from schemas.payment_plan import PaymentPlanCreate
from schemas.project import PhaseCreate, ProjectCreate, ProjectUpdate
from schemas.unit import UnitCreate, UnitUpdate


class InventoryError(Exception):
    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def _piastres(egp) -> int | None:
    return None if egp is None else egp_to_piastres(egp)


def _now() -> _dt.datetime:
    return _dt.datetime.now(_dt.timezone.utc)


def _point(lat, lng):
    if lat is None or lng is None:
        return None
    return func.ST_SetSRID(func.ST_MakePoint(float(lng), float(lat)), 4326)


class InventoryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.projects = ProjectRepository(session)
        self.phases = PhaseRepository(session)
        self.units = UnitRepository(session)
        self.plans = PaymentPlanRepository(session)
        self.viz = UnitVisualizationRepository(session)

    # ── ownership ────────────────────────────────────────────────
    async def _owned_project(self, developer_id: int, project_id: int) -> Project:
        """Resolve a project this developer owns, or 404.

        A project that exists under a *different* developer answers exactly as
        one that does not exist. Distinguishing the two would let any developer
        walk the id space and learn how many projects their competitors have,
        which is the enumeration problem §14 is about — the resource is simply
        not there as far as this tenant is concerned.
        """
        project = await self.projects.get(project_id)
        if project is None or project.developer_id != developer_id:
            raise InventoryError("project not found", status_code=404)
        return project

    # ── projects ─────────────────────────────────────────────────
    async def create_project(self, developer_id: int, data: ProjectCreate) -> Project:
        project = Project(
            developer_id=developer_id,
            starting_price_piastres=_piastres(data.starting_price),
            location=_point(data.latitude, data.longitude),
            **data.model_dump(exclude={"starting_price"}),
        )
        await self.projects.add(project)
        await self.session.commit()
        return await self.projects.get_full(project.id)  # type: ignore[return-value]

    async def update_project(
        self, developer_id: int, project_id: int, data: ProjectUpdate
    ) -> Project:
        project = await self._owned_project(developer_id, project_id)
        patch = data.model_dump(exclude_unset=True)
        if "starting_price" in patch:
            project.starting_price_piastres = _piastres(patch.pop("starting_price"))
        for field, value in patch.items():
            setattr(project, field, value)
        if "latitude" in patch or "longitude" in patch:
            project.location = _point(project.latitude, project.longitude)
        await self.session.commit()
        return await self.projects.get_full(project.id)  # type: ignore[return-value]

    async def create_phase(
        self, developer_id: int, project_id: int, data: PhaseCreate
    ) -> Phase:
        await self._owned_project(developer_id, project_id)
        phase = Phase(project_id=project_id, **data.model_dump())
        await self.phases.add(phase)
        await self.session.commit()
        return phase

    # ── units ────────────────────────────────────────────────────
    async def create_unit(
        self,
        developer_id: int,
        project_id: int,
        data: UnitCreate,
        *,
        source: VerificationSource = VerificationSource.MANUAL_ADMIN,
        commit: bool = True,
    ) -> Unit:
        await self._owned_project(developer_id, project_id)
        if await self.units.by_number(project_id, data.unit_number):
            raise InventoryError(
                f"unit {data.unit_number!r} already exists in this project", status_code=409
            )
        if data.phase_id is not None:
            phase = await self.phases.get(data.phase_id)
            if phase is None or phase.project_id != project_id:
                raise InventoryError("phase_id does not belong to this project")

        now = _now()
        unit = Unit(
            project_id=project_id,
            price_piastres=egp_to_piastres(data.price),
            maintenance_fee_piastres=_piastres(data.maintenance_fee),
            last_verified_at=now,
            price_verified_at=now,
            availability_verified_at=now,
            verification_source=source,
            **data.model_dump(exclude={"price", "maintenance_fee"}),
        )
        await self.units.add(unit)
        if commit:
            await self.session.commit()
            return await self.units.get_full(unit.id)  # type: ignore[return-value]
        return unit

    async def update_unit(
        self,
        developer_id: int,
        project_id: int,
        unit_id: int,
        data: UnitUpdate,
        *,
        source: VerificationSource = VerificationSource.MANUAL_ADMIN,
        commit: bool = True,
    ) -> Unit:
        await self._owned_project(developer_id, project_id)
        unit = await self.units.get(unit_id)
        if unit is None or unit.project_id != project_id:
            raise InventoryError("unit not found", status_code=404)

        patch = data.model_dump(exclude_unset=True)
        now = _now()
        unit.last_verified_at = now
        unit.verification_source = source

        if "price" in patch:
            unit.price_piastres = egp_to_piastres(patch.pop("price"))
            unit.price_verified_at = now
        if "maintenance_fee" in patch:
            unit.maintenance_fee_piastres = _piastres(patch.pop("maintenance_fee"))
        if "status" in patch:
            unit.availability_verified_at = now
        for field, value in patch.items():
            setattr(unit, field, value)

        if commit:
            await self.session.commit()
            return await self.units.get_full(unit.id)  # type: ignore[return-value]
        return unit

    async def delete_unit(self, developer_id: int, project_id: int, unit_id: int) -> None:
        await self._owned_project(developer_id, project_id)
        unit = await self.units.get(unit_id)
        if unit is None or unit.project_id != project_id:
            raise InventoryError("unit not found", status_code=404)
        await self.session.delete(unit)
        await self.session.commit()

    async def mark_verified(
        self,
        developer_id: int,
        project_id: int,
        unit_ids: list[int],
        *,
        source: VerificationSource = VerificationSource.DEVELOPER_DASHBOARD,
    ) -> int:
        await self._owned_project(developer_id, project_id)
        now = _now()
        n = 0
        for uid in unit_ids:
            unit = await self.units.get(uid)
            if unit and unit.project_id == project_id:
                unit.last_verified_at = now
                unit.price_verified_at = now
                unit.availability_verified_at = now
                unit.verification_source = source
                n += 1
        await self.session.commit()
        return n

    # ── payment plans ────────────────────────────────────────────
    async def create_payment_plan(
        self, developer_id: int, project_id: int, data: PaymentPlanCreate
    ) -> PaymentPlan:
        await self._owned_project(developer_id, project_id)
        if data.unit_id is not None:
            unit = await self.units.get(data.unit_id)
            if unit is None or unit.project_id != project_id:
                raise InventoryError("unit_id does not belong to this project")

        plan = PaymentPlan(
            project_id=project_id,
            unit_id=data.unit_id,
            name=data.name,
            down_payment_percentage=data.down_payment_percentage,
            down_payment_piastres=_piastres(data.down_payment),
            installment_frequency=data.installment_frequency,
            installment_period_months=data.installment_period_months,
            installment_piastres=_piastres(data.installment_amount),
            balloon_payment_piastres=_piastres(data.balloon_payment),
            maintenance_percentage=data.maintenance_percentage,
            maintenance_piastres=_piastres(data.maintenance_amount),
            total_price_piastres=_piastres(data.total_price),
            custom_schedule=[
                {"month": e.month, "amount_piastres": egp_to_piastres(e.amount), "label": e.label}
                for e in data.custom_schedule
            ],
        )
        await self.plans.add(plan)
        await self.session.commit()
        return plan


def is_fresh(unit: Unit, *, days: int) -> bool:
    ts = unit.availability_verified_at or unit.last_verified_at
    if ts is None:
        return False
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=_dt.timezone.utc)
    return (_now() - ts) <= _dt.timedelta(days=days)


def availability_label(unit: Unit, *, days: int) -> str:
    """Report §40: never over-claim availability for stale inventory."""
    from core.enums import UnitStatus

    if unit.status != UnitStatus.AVAILABLE:
        return f"Status: {unit.status.value}"
    if is_fresh(unit, days=days):
        return "Available — verified recently"
    return "Availability requires confirmation"
