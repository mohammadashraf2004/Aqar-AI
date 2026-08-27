"""Developer dashboard + analytics aggregation (frontend spec §39, §51).

Read-only counts from the developer's own data — no BI, no forecasting.
"""
from __future__ import annotations

import datetime as _dt

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from models.db_schemes.lead import Lead, Viewing
from models.db_schemes.project import Project
from models.db_schemes.unit import Unit


async def developer_analytics(session: AsyncSession, developer_id: int) -> dict:
    s = get_settings()
    fresh_cutoff = _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(days=s.INVENTORY_FRESHNESS_DAYS)

    proj_ids = (
        await session.execute(select(Project.id).where(Project.developer_id == developer_id))
    ).scalars().all()

    units_by_status: dict[str, int] = {}
    total_units = fresh_units = 0
    if proj_ids:
        rows = (
            await session.execute(
                select(Unit.status, func.count())
                .where(Unit.project_id.in_(proj_ids))
                .group_by(Unit.status)
            )
        ).all()
        units_by_status = {str(st): n for st, n in rows}
        total_units = sum(units_by_status.values())
        fresh_units = int(
            (
                await session.execute(
                    select(func.count())
                    .select_from(Unit)
                    .where(
                        Unit.project_id.in_(proj_ids),
                        Unit.availability_verified_at.isnot(None),
                        Unit.availability_verified_at >= fresh_cutoff,
                    )
                )
            ).scalar_one()
        )

    lead_rows = (
        await session.execute(
            select(Lead.status, func.count())
            .where(Lead.developer_id == developer_id)
            .group_by(Lead.status)
        )
    ).all()
    leads_by_status = {str(st): n for st, n in lead_rows}

    new_leads = leads_by_status.get("new", 0) + leads_by_status.get("qualified", 0)
    viewings_total = int(
        (
            await session.execute(
                select(func.count())
                .select_from(Viewing)
                .join(Unit, Viewing.unit_id == Unit.id)
                .where(Unit.project_id.in_(proj_ids) if proj_ids else False)
            )
        ).scalar_one()
    )

    return {
        "projects": len(proj_ids),
        "units_total": total_units,
        "units_by_status": units_by_status,
        "units_available": units_by_status.get("available", 0),
        "units_reserved": units_by_status.get("reserved", 0),
        "units_sold": units_by_status.get("sold", 0),
        "leads_total": sum(leads_by_status.values()),
        "leads_by_status": leads_by_status,
        "leads_new": new_leads,
        "viewings_total": viewings_total,
        "inventory_fresh_pct": round(fresh_units / total_units * 100, 1) if total_units else None,
        "inventory_stale_units": total_units - fresh_units if total_units else 0,
        "freshness_window_days": s.INVENTORY_FRESHNESS_DAYS,
    }
