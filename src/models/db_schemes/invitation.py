from __future__ import annotations

import datetime as _dt
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.enums import UserRole
from database.base import Base, PKMixin, TimestampMixin
from models.db_schemes.common import pg_enum

if TYPE_CHECKING:
    from models.db_schemes.developer import Developer


class DeveloperInvitation(Base, PKMixin, TimestampMixin):
    """A pending offer of membership in a developer's tenant (security spec §12, §13).

    The same shape as a password reset (§8): only the SHA-256 of the token is
    stored, so a database read cannot be replayed into an unearned membership.
    The token itself exists once, in the response that created it, and is
    handed to the inviting admin to deliver.

    Lifecycle is derived from three nullable timestamps rather than a status
    column, so the row is also its own audit trail — you can always see when an
    invitation was issued, whether it was taken up, and by whom.
    """

    __tablename__ = "developer_invitations"

    developer_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("developers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    role: Mapped[UserRole] = mapped_column(pg_enum(UserRole, "user_role"), nullable=False)

    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    expires_at: Mapped[_dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # The inviter is kept for accountability, but an invitation outlives the
    # account that sent it — SET NULL rather than CASCADE.
    invited_by_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    accepted_at: Mapped[_dt.datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    accepted_by_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    revoked_at: Mapped[_dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    developer: Mapped[Developer] = relationship()

    __table_args__ = (
        # The pending-invitations list for one tenant is the hot read.
        Index("ix_developer_invitations_developer_id_email", "developer_id", "email"),
    )

    @property
    def is_pending(self) -> bool:
        return self.accepted_at is None and self.revoked_at is None and not self.is_expired

    @property
    def is_expired(self) -> bool:
        if self.accepted_at is not None or self.revoked_at is not None:
            return False
        return self.expires_at <= _dt.datetime.now(_dt.timezone.utc)
