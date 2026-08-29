"""Idempotent demo inventory: Egyptian projects, units and payment plans.

    python -m scripts.seed_demo_inventory            # from src/, dev env
    python -m scripts.seed_demo_inventory --purge    # remove it again

Dev/demo only. Every project is keyed by ``name`` under the ``demo-developer``
created by ``scripts.seed``, so re-running is safe and ``--purge`` takes the
whole set back out. Without this the apps have nothing to render and every
list, rail and search result is an empty state.

Prices are integer piastres throughout (1 EGP = 100 piastres, D11) — never
floats. Areas are metres². No images are attached: object storage is empty in a
fresh dev environment, and a card with a missing photo is a first-class state
the apps are built to handle.
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as _dt

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from core.enums import (
    Finishing,
    InstallmentFrequency,
    ProjectStatus,
    PropertyType,
    UnitStatus,
    VisualizationStatus,
)
from core.logging import get_logger
from core.money import egp_to_piastres
from database.session import dispose_engine, session_scope
from models.db_schemes.developer import Developer
from models.db_schemes.payment_plan import PaymentPlan
from models.db_schemes.project import Project
from models.db_schemes.unit import Unit, UnitVisualization

log = get_logger("seed_demo")

DEV_SLUG = "demo-developer"


def _egp(amount: int) -> int:
    return egp_to_piastres(amount)


def _months(n: int) -> _dt.date:
    return _dt.date.today() + _dt.timedelta(days=30 * n)


# ── The catalogue ────────────────────────────────────────────────────────────
# Four projects across the areas Egyptian buyers actually shortlist, priced in
# the ranges those areas actually trade in, so search filters ("under 10M",
# "3 bedrooms", "North Coast") return something plausible rather than something
# uniform.

PROJECTS: list[dict] = [
    {
        "name": "Palm Heights",
        "description": (
            "Gated compound off the Ring Road with 18 feddans of landscape, a clubhouse "
            "and a central lagoon. Ten minutes from Cairo Festival City."
        ),
        "city": "New Cairo",
        "area": "Fifth Settlement",
        "project_type": PropertyType.APARTMENT,
        "status": ProjectStatus.UNDER_CONSTRUCTION,
        "delivery_months": 24,
        "amenities": ["Clubhouse", "Lagoon", "Gym", "24/7 security", "Kids area", "Retail strip"],
        "latitude": 30.0131,
        "longitude": 31.4969,
        "plan": {
            "name": "10% down · 8 years",
            "down_payment_percentage": 10,
            "installment_period_months": 96,
            "maintenance_percentage": 8,
        },
        "units": [
            ("A-101", PropertyType.APARTMENT, 128, 2, 2, 1, 6_400_000, Finishing.SEMI_FINISHED, "Garden", True),
            ("A-204", PropertyType.APARTMENT, 165, 3, 3, 2, 8_950_000, Finishing.SEMI_FINISHED, "Lagoon", True),
            ("A-307", PropertyType.APARTMENT, 191, 3, 3, 3, 11_200_000, Finishing.FULLY_FINISHED, "Lagoon", False),
            ("B-012", PropertyType.DUPLEX, 245, 4, 4, 0, 15_800_000, Finishing.SEMI_FINISHED, "Garden", False),
            ("B-901", PropertyType.PENTHOUSE, 268, 4, 4, 9, 19_500_000, Finishing.FULLY_FINISHED, "Panoramic", True),
        ],
    },
    {
        "name": "Marina Bay",
        "description": (
            "Chalets on a 700 m private beach at kilometre 132, terraced so every row "
            "keeps a sea view. Delivered fully finished with kitchens."
        ),
        "city": "North Coast",
        "area": "Sidi Abdel Rahman",
        "project_type": PropertyType.CHALET,
        "status": ProjectStatus.PARTIALLY_DELIVERED,
        "delivery_months": 6,
        "amenities": ["Private beach", "Infinity pool", "Beach bar", "Water sports", "Concierge"],
        "latitude": 30.9421,
        "longitude": 28.8102,
        "plan": {
            "name": "20% down · 5 years",
            "down_payment_percentage": 20,
            "installment_period_months": 60,
            "maintenance_percentage": 10,
        },
        "units": [
            ("C-08", PropertyType.CHALET, 95, 2, 2, 0, 7_300_000, Finishing.FURNISHED, "Sea", False),
            ("C-14", PropertyType.CHALET, 118, 3, 2, 1, 9_650_000, Finishing.FURNISHED, "Sea", True),
            ("C-21", PropertyType.CHALET, 140, 3, 3, 1, 12_400_000, Finishing.FURNISHED, "Sea", False),
            ("V-03", PropertyType.VILLA, 310, 5, 5, 0, 28_000_000, Finishing.FULLY_FINISHED, "Beachfront", True),
        ],
    },
    {
        "name": "Zed Towers",
        "description": (
            "Two residential towers over a retail podium, walking distance to Arkan Plaza. "
            "Ready to move, fully finished with central air conditioning."
        ),
        "city": "Sheikh Zayed",
        "area": "Zayed 2000",
        "project_type": PropertyType.APARTMENT,
        "status": ProjectStatus.DELIVERED,
        "delivery_months": 0,
        "amenities": ["Sky lounge", "Covered parking", "Gym", "Concierge", "Smart home"],
        "latitude": 30.0195,
        "longitude": 30.9760,
        "plan": {
            "name": "Cash — 12% discount",
            "down_payment_percentage": 100,
            "installment_period_months": 0,
            "maintenance_percentage": 6,
        },
        "units": [
            ("T1-0505", PropertyType.STUDIO, 62, 1, 1, 5, 4_150_000, Finishing.FULLY_FINISHED, "City", False),
            ("T1-1102", PropertyType.APARTMENT, 134, 2, 2, 11, 8_700_000, Finishing.FULLY_FINISHED, "City", True),
            ("T2-1401", PropertyType.APARTMENT, 172, 3, 3, 14, 13_900_000, Finishing.FULLY_FINISHED, "Golf", False),
        ],
    },
    {
        "name": "Nile Vista",
        "description": (
            "First phase of a 300-feddan masterplan on the Suez Road, aimed at first-time "
            "buyers. Core-and-shell delivery keeps the entry price down."
        ),
        "city": "Mostakbal City",
        "area": "Phase 1",
        "project_type": PropertyType.APARTMENT,
        "status": ProjectStatus.UNDER_CONSTRUCTION,
        "delivery_months": 36,
        "amenities": ["Central park", "Mosque", "School", "Cycling track", "Commercial hub"],
        "latitude": 30.0620,
        "longitude": 31.6440,
        "plan": {
            "name": "5% down · 10 years",
            "down_payment_percentage": 5,
            "installment_period_months": 120,
            "maintenance_percentage": 8,
        },
        "units": [
            ("N-A12", PropertyType.APARTMENT, 88, 2, 1, 1, 3_200_000, Finishing.CORE_AND_SHELL, "Park", False),
            ("N-B04", PropertyType.APARTMENT, 112, 3, 2, 2, 4_450_000, Finishing.CORE_AND_SHELL, "Park", True),
            ("N-C09", PropertyType.APARTMENT, 145, 3, 2, 4, 5_900_000, Finishing.SEMI_FINISHED, "Street", False),
            ("N-T02", PropertyType.TOWNHOUSE, 210, 4, 3, 0, 9_100_000, Finishing.CORE_AND_SHELL, "Garden", False),
        ],
    },
]

# One unit per project is held back so the availability badge has something to
# say other than "Available" — the status colour code is only legible when more
# than one status is on screen.
NON_AVAILABLE = {"A-307": UnitStatus.RESERVED, "C-21": UnitStatus.SOLD, "T1-0505": UnitStatus.RESERVED}


async def seed() -> None:
    async with session_scope() as s:
        dev = (
            await s.execute(select(Developer).where(Developer.slug == DEV_SLUG))
        ).scalar_one_or_none()
        if dev is None:
            raise SystemExit(
                "No 'demo-developer'. Run `python -m scripts.seed` first — it creates the "
                "platform admin and the developer this inventory hangs off."
            )

        created_projects = created_units = 0
        for spec in PROJECTS:
            project = (
                await s.execute(
                    select(Project)
                    .where(Project.developer_id == dev.id, Project.name == spec["name"])
                    .options(selectinload(Project.units))
                )
            ).scalar_one_or_none()

            cheapest = min(u[6] for u in spec["units"])
            # A freshly added Project has no loaded `units` collection, and
            # touching it would fire a lazy SELECT — which async SQLAlchemy
            # refuses outside a greenlet. Track the numbers ourselves instead.
            existing: set[str] = (
                {u.unit_number for u in project.units} if project is not None else set()
            )
            if project is None:
                project = Project(
                    developer_id=dev.id,
                    name=spec["name"],
                    description=spec["description"],
                    city=spec["city"],
                    area=spec["area"],
                    project_type=spec["project_type"],
                    status=spec["status"],
                    delivery_date=_months(spec["delivery_months"]),
                    starting_price_piastres=_egp(cheapest),
                    amenities=list(spec["amenities"]),
                    latitude=spec["latitude"],
                    longitude=spec["longitude"],
                )
                s.add(project)
                await s.flush()
                created_projects += 1
                log.info("seed_demo.project_created", name=project.name)

            first_unit: Unit | None = None
            for (
                number,
                ptype,
                area,
                beds,
                baths,
                floor,
                price_egp,
                finishing,
                view,
                has_3d,
            ) in spec["units"]:
                if number in existing:
                    continue
                unit = Unit(
                    project_id=project.id,
                    unit_number=number,
                    property_type=ptype,
                    area=area,
                    bedrooms=beds,
                    bathrooms=baths,
                    floor=floor,
                    view=view,
                    finishing=finishing,
                    price_piastres=_egp(price_egp),
                    maintenance_fee_piastres=_egp(price_egp) // 100,
                    status=NON_AVAILABLE.get(number, UnitStatus.AVAILABLE),
                    delivery_date=_months(spec["delivery_months"]),
                )
                s.add(unit)
                await s.flush()
                created_units += 1
                first_unit = first_unit or unit

                # `has_3d` drives the "Explore in 3D" rail and the Has-3D filter.
                # The row is what the API reads; no model file is uploaded here,
                # so the viewer itself stays empty until a developer uploads one.
                if has_3d:
                    s.add(
                        UnitVisualization(
                            unit_id=unit.id,
                            has_3d=True,
                            visualization_status=VisualizationStatus.AVAILABLE,
                        )
                    )

            plan_spec = spec["plan"]
            plan = (
                await s.execute(
                    select(PaymentPlan).where(
                        PaymentPlan.project_id == project.id,
                        PaymentPlan.name == plan_spec["name"],
                    )
                )
            ).scalar_one_or_none()
            if plan is None:
                months = plan_spec["installment_period_months"]
                total = _egp(cheapest)
                down = total * plan_spec["down_payment_percentage"] // 100
                s.add(
                    PaymentPlan(
                        project_id=project.id,
                        name=plan_spec["name"],
                        down_payment_percentage=plan_spec["down_payment_percentage"],
                        down_payment_piastres=down,
                        installment_frequency=InstallmentFrequency.MONTHLY,
                        installment_period_months=months or None,
                        installment_piastres=((total - down) // months) if months else None,
                        maintenance_percentage=plan_spec["maintenance_percentage"],
                        maintenance_piastres=total
                        * plan_spec["maintenance_percentage"]
                        // 100,
                        total_price_piastres=total,
                    )
                )

        log.info("seed_demo.done", projects=created_projects, units=created_units)
        print(f"demo inventory: +{created_projects} projects, +{created_units} units")

    await dispose_engine()


async def purge() -> None:
    async with session_scope() as s:
        dev = (
            await s.execute(select(Developer).where(Developer.slug == DEV_SLUG))
        ).scalar_one_or_none()
        if dev is None:
            print("nothing to purge")
            return
        names = [p["name"] for p in PROJECTS]
        projects = (
            (
                await s.execute(
                    select(Project).where(
                        Project.developer_id == dev.id, Project.name.in_(names)
                    )
                )
            )
            .scalars()
            .all()
        )
        for p in projects:
            # Units, visualizations and payment plans all cascade from the project.
            await s.delete(p)
        print(f"purged {len(projects)} demo projects")

    await dispose_engine()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--purge", action="store_true", help="remove the demo inventory again")
    args = ap.parse_args()
    asyncio.run(purge() if args.purge else seed())
