from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import selectinload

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
