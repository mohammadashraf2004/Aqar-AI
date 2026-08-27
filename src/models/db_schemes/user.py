from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.enums import Language, UserRole
from database.base import Base, PKMixin, TimestampMixin
from models.db_schemes.common import jsonb_dict, pg_enum

if TYPE_CHECKING:
    from models.db_schemes.developer import Developer
    from models.db_schemes.lead import Lead, SavedUnit


class User(Base, PKMixin, TimestampMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    phone: Mapped[str | None] = mapped_column(String(32), unique=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    locale: Mapped[Language] = mapped_column(
        pg_enum(Language, "language"), default=Language.AR, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Platform-level role. Developer scoping is via DeveloperMember rows.
    role: Mapped[UserRole] = mapped_column(
        pg_enum(UserRole, "user_role"), default=UserRole.USER, nullable=False
    )

    # Lightweight preference profile (report §38). Not PII beyond what the user gives.
    preferences: Mapped[dict] = mapped_column(
        JSONB, default=jsonb_dict, server_default="{}", nullable=False
    )

    memberships: Mapped[list[DeveloperMember]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    leads: Mapped[list[Lead]] = relationship(back_populates="user")
    saved_units: Mapped[list[SavedUnit]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class DeveloperMember(Base, PKMixin, TimestampMixin):
    """Links a user to a developer with a scoped role (DEVELOPER_ADMIN / DEVELOPER_SALES)."""

    __tablename__ = "developer_members"

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    developer_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("developers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[UserRole] = mapped_column(pg_enum(UserRole, "user_role"), nullable=False)

    user: Mapped[User] = relationship(back_populates="memberships")
    developer: Mapped[Developer] = relationship(back_populates="members")

    __table_args__ = (
        UniqueConstraint("user_id", "developer_id", name="uq_developer_members_user_id"),
    )
