"""Team management: roster, invitations, role changes (security spec §12, §13, §17).

Note what request bodies here do *not* carry: ``developer_id`` (it comes from
the authenticated path dependency), ``user_id`` (resolved from the invitation),
and any way to name ``platform_admin``. A tenant admin manages a tenant; they
cannot mint platform-wide access from inside it.
"""
from __future__ import annotations

import datetime as _dt
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from core.enums import UserRole
from schemas.common import ORMModel, StrictModel

# The only two roles a developer admin may hand out inside their own tenant.
TenantRole = Literal[UserRole.DEVELOPER_ADMIN, UserRole.DEVELOPER_SALES]


class MemberOut(ORMModel):
    """One row of the team roster."""

    id: int
    user_id: int
    email: str
    full_name: str | None
    role: UserRole
    is_active: bool
    joined_at: _dt.datetime | None = None


class MemberRoleUpdate(StrictModel):
    role: TenantRole


class InvitationCreate(StrictModel):
    email: EmailStr
    role: TenantRole = UserRole.DEVELOPER_SALES


class InvitationOut(ORMModel):
    id: int
    email: str
    role: UserRole
    expires_at: _dt.datetime
    created_at: _dt.datetime
    invited_by_email: str | None = None


class InvitationCreated(BaseModel):
    """The one and only time the token is visible.

    Only its SHA-256 is stored, so this response — and the link built from it —
    cannot be reconstructed later. Losing it means reissuing the invitation,
    which is deliberate: it makes a leaked link revocable rather than eternal.
    """

    invitation: InvitationOut
    token: str


class InvitationPreview(BaseModel):
    """What an unauthenticated visitor is told about the link they opened.

    Deliberately thin. It names the organisation so the invitee knows what they
    are joining, and the email so they know which account it binds to — nothing
    about the tenant's size, members, or inventory.
    """

    developer_name: str
    email: str
    role: UserRole
    expires_at: _dt.datetime
    # True when the address already has an account, so the accept page can ask
    # to sign in rather than for a new password.
    account_exists: bool


# The token travels in the request *body*, never the path or query string.
# A URL is written to access logs, proxy logs and Referer headers; a
# single-use credential should not be (§5, §56).
TOKEN = Field(min_length=16, max_length=256)


class InvitationTokenRequest(StrictModel):
    token: str = TOKEN


class InvitationAccept(StrictModel):
    """Accepting an invitation.

    ``password`` and ``full_name`` apply only when the invited address has no
    account yet. If it does, the invitee must be signed in as that account —
    holding the link is not, by itself, permission to alter someone else's
    account.
    """

    token: str = TOKEN
    # Same bounds as ``schemas.auth.PASSWORD`` — long enough to matter, short
    # enough that argon2 does not become the DoS.
    password: str | None = Field(default=None, min_length=12, max_length=128)
    full_name: str | None = Field(default=None, max_length=200)
