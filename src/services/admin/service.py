from __future__ import annotations

import re

from sqlalchemy.ext.asyncio import AsyncSession

from core.enums import UserRole
from models.db_schemes.developer import Developer
from models.db_schemes.user import DeveloperMember
from repositories.developer_repository import DeveloperRepository
from repositories.user_repository import DeveloperMemberRepository, UserRepository
from schemas.developer import DeveloperCreate


class AdminError(Exception):
    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def _slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "developer"


class AdminService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.developers = DeveloperRepository(session)
        self.users = UserRepository(session)
        self.members = DeveloperMemberRepository(session)

    async def create_developer(self, data: DeveloperCreate) -> Developer:
        slug = data.slug or _slugify(data.name)
        if await self.developers.get_by_slug(slug):
            raise AdminError(f"developer slug {slug!r} already exists", status_code=409)
        dev = Developer(**{**data.model_dump(), "slug": slug})
        await self.developers.add(dev)
        await self.session.commit()
        return dev

    async def add_member(
        self, developer_id: int, *, email: str, role: UserRole
    ) -> DeveloperMember:
        if role not in (UserRole.DEVELOPER_ADMIN, UserRole.DEVELOPER_SALES):
            raise AdminError("role must be developer_admin or developer_sales")
        if await self.developers.get(developer_id) is None:
            raise AdminError("developer not found", status_code=404)
        user = await self.users.get_by_email(email)
        if user is None:
            raise AdminError("no user with that email", status_code=404)
        if await self.members.membership(user.id, developer_id):
            raise AdminError("user is already a member of this developer", status_code=409)

        member = DeveloperMember(user_id=user.id, developer_id=developer_id, role=role)
        await self.members.add(member)
        # promote the platform-level role so scoped dependencies resolve
        if user.role == UserRole.USER:
            user.role = role
        await self.session.commit()
        return member
