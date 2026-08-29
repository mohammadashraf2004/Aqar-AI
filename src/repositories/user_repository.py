from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from core.enums import UserRole
from models.db_schemes.user import DeveloperMember, User
from repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    async def get_by_email(self, email: str) -> User | None:
        return await self.get_by(email=email.lower().strip())

    async def get_with_memberships(self, user_id: int) -> User | None:
        stmt = (
            select(User)
            .where(User.id == user_id)
            .options(selectinload(User.memberships))
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def email_exists(self, email: str) -> bool:
        return await self.get_by_email(email) is not None


class DeveloperMemberRepository(BaseRepository[DeveloperMember]):
    model = DeveloperMember

    async def for_user(self, user_id: int) -> list[DeveloperMember]:
        return list(await self.list(user_id=user_id, limit=100))

    async def membership(self, user_id: int, developer_id: int) -> DeveloperMember | None:
        return await self.get_by(user_id=user_id, developer_id=developer_id)

    async def for_developer(self, developer_id: int) -> list[DeveloperMember]:
        """The tenant's roster, each row's user eagerly loaded.

        The team page renders a name and email per row; without the eager load
        that is one lazy SELECT per member during response serialization.
        """
        stmt = (
            select(DeveloperMember)
            .where(DeveloperMember.developer_id == developer_id)
            .options(selectinload(DeveloperMember.user))
            .order_by(DeveloperMember.created_at.asc())
            .limit(500)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def count_admins(self, developer_id: int, *, excluding_id: int | None = None) -> int:
        """How many developer admins this tenant would have left.

        Used to refuse the demotion or removal that would strand a tenant with
        no administrator — recoverable only by a platform admin, out of band.
        """
        stmt = select(func.count()).select_from(DeveloperMember).where(
            DeveloperMember.developer_id == developer_id,
            DeveloperMember.role == UserRole.DEVELOPER_ADMIN,
        )
        if excluding_id is not None:
            stmt = stmt.where(DeveloperMember.id != excluding_id)
        return int((await self.session.execute(stmt)).scalar_one())
