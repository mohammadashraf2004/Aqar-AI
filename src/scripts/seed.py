"""Idempotent dev seed: platform admin + demo developer + admin membership.

    python -m scripts.seed            # from src/, with the realestate-mvp env

Credentials come from env (SEED_ADMIN_EMAIL / SEED_ADMIN_PASSWORD) or fall back
to admin@example.com / admin12345.
"""
from __future__ import annotations

import asyncio
import os

from sqlalchemy import select

from core.enums import UserRole
from core.logging import get_logger
from core.security import hash_password
from database.session import dispose_engine, session_scope
from models.db_schemes.developer import Developer
from models.db_schemes.user import DeveloperMember, User

log = get_logger("seed")

ADMIN_EMAIL = os.environ.get("SEED_ADMIN_EMAIL", "admin@example.com").lower()
ADMIN_PASSWORD = os.environ.get("SEED_ADMIN_PASSWORD", "admin12345")
DEV_SLUG = "demo-developer"


async def main() -> None:
    async with session_scope() as s:
        admin = (
            await s.execute(select(User).where(User.email == ADMIN_EMAIL))
        ).scalar_one_or_none()
        if admin is None:
            admin = User(
                email=ADMIN_EMAIL,
                password_hash=hash_password(ADMIN_PASSWORD),
                full_name="Platform Admin",
                role=UserRole.PLATFORM_ADMIN,
            )
            s.add(admin)
            await s.flush()
            log.info("seed.admin_created", email=ADMIN_EMAIL)
        else:
            log.info("seed.admin_exists", email=ADMIN_EMAIL)

        dev = (
            await s.execute(select(Developer).where(Developer.slug == DEV_SLUG))
        ).scalar_one_or_none()
        if dev is None:
            dev = Developer(name="Demo Developer", slug=DEV_SLUG, description="seed data")
            s.add(dev)
            await s.flush()
            log.info("seed.developer_created", slug=DEV_SLUG)

        link = (
            await s.execute(
                select(DeveloperMember).where(
                    DeveloperMember.user_id == admin.id,
                    DeveloperMember.developer_id == dev.id,
                )
            )
        ).scalar_one_or_none()
        if link is None:
            s.add(
                DeveloperMember(
                    user_id=admin.id, developer_id=dev.id, role=UserRole.DEVELOPER_ADMIN
                )
            )
            log.info("seed.membership_created")

    await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
