from __future__ import annotations

import datetime as _dt

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from models.db_schemes.invitation import DeveloperInvitation
from repositories.base import BaseRepository


class InvitationRepository(BaseRepository[DeveloperInvitation]):
    model = DeveloperInvitation

    async def by_token_hash(self, token_hash: str) -> DeveloperInvitation | None:
        """Look an invitation up by the hash of its token, developer eagerly loaded.

        The accept page needs the developer's name to tell the invitee what
        they are joining, and it is unauthenticated — so the join happens here
        rather than as lazy IO during serialization.
        """
        stmt = (
            select(DeveloperInvitation)
            .where(DeveloperInvitation.token_hash == token_hash)
            .options(selectinload(DeveloperInvitation.developer))
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def pending_for_developer(self, developer_id: int) -> list[DeveloperInvitation]:
        """Live invitations only — not accepted, not revoked, not expired."""
        now = _dt.datetime.now(_dt.timezone.utc)
        stmt = (
            select(DeveloperInvitation)
            .where(
                DeveloperInvitation.developer_id == developer_id,
                DeveloperInvitation.accepted_at.is_(None),
                DeveloperInvitation.revoked_at.is_(None),
                DeveloperInvitation.expires_at > now,
            )
            .order_by(DeveloperInvitation.created_at.desc())
            .limit(200)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def pending_for_email(
        self, developer_id: int, email: str
    ) -> DeveloperInvitation | None:
        now = _dt.datetime.now(_dt.timezone.utc)
        stmt = (
            select(DeveloperInvitation)
            .where(
                DeveloperInvitation.developer_id == developer_id,
                DeveloperInvitation.email == email.lower().strip(),
                DeveloperInvitation.accepted_at.is_(None),
                DeveloperInvitation.revoked_at.is_(None),
                DeveloperInvitation.expires_at > now,
            )
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()
