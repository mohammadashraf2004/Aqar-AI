"""Team management for a developer tenant (security spec §12, §13, §17, §57).

This is the service behind the portal's Team page: who belongs to a developer,
what they may do, and how someone new is let in. It replaces the previous
arrangement, where the only route to a membership was a platform admin calling
``/admin/developers/{id}/members`` by hand.

Three rules shape everything here:

* **A tenant admin administers a tenant, not the platform.** The only roles
  this service will ever write are ``DEVELOPER_ADMIN`` and ``DEVELOPER_SALES``;
  ``PLATFORM_ADMIN`` is unreachable from any code path below.
* **A tenant must never be left without an administrator.** Demoting or
  removing the last admin is refused, because recovering from it needs a
  platform admin and an out-of-band conversation.
* **Holding an invitation link is not permission to alter an existing
  account.** If the invited address already has one, the invitee has to be
  signed in as it; the link only decides which tenant they join.

Revocation is immediate and needs no token surgery: authorization reads
memberships from the database on every request (``current_developer_id``), so a
removed member's still-valid JWT stops opening tenant doors the moment the row
is gone.
"""
from __future__ import annotations

import datetime as _dt

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.enums import UserRole
from core.security import generate_reset_token, hash_password, hash_reset_token
from models.db_schemes.invitation import DeveloperInvitation
from models.db_schemes.user import DeveloperMember, User
from repositories.developer_repository import DeveloperRepository
from repositories.invitation_repository import InvitationRepository
from repositories.user_repository import DeveloperMemberRepository, UserRepository

TENANT_ROLES = (UserRole.DEVELOPER_ADMIN, UserRole.DEVELOPER_SALES)


class TeamError(Exception):
    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class TeamService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.members = DeveloperMemberRepository(session)
        self.invitations = InvitationRepository(session)
        self.developers = DeveloperRepository(session)

    # ── roster ──────────────────────────────────────────────────
    async def roster(self, developer_id: int) -> list[DeveloperMember]:
        return await self.members.for_developer(developer_id)

    async def _member_in(self, developer_id: int, member_id: int) -> DeveloperMember:
        """Load a membership row, refusing one that belongs to another tenant.

        A 404 rather than a 403: the caller has no business learning that a
        given membership id exists somewhere else on the platform (§14).
        """
        member = await self.members.get(member_id)
        if member is None or member.developer_id != developer_id:
            raise TeamError("member not found", status_code=404)
        return member

    async def change_role(
        self, developer_id: int, member_id: int, *, role: UserRole, actor_user_id: int
    ) -> DeveloperMember:
        if role not in TENANT_ROLES:
            raise TeamError("role must be developer_admin or developer_sales", status_code=422)
        member = await self._member_in(developer_id, member_id)
        if member.user_id == actor_user_id:
            # Self-demotion is the most common way an organisation locks itself
            # out of its own tenant. Another admin can always do it.
            raise TeamError("you cannot change your own role", status_code=409)
        if member.role == role:
            return member
        if member.role == UserRole.DEVELOPER_ADMIN and role != UserRole.DEVELOPER_ADMIN:
            await self._assert_not_last_admin(developer_id, member.id)

        member.role = role
        await self.session.flush()
        await self._sync_platform_role(member.user_id)
        await self.session.commit()
        return member

    async def remove_member(
        self, developer_id: int, member_id: int, *, actor_user_id: int
    ) -> DeveloperMember:
        member = await self._member_in(developer_id, member_id)
        if member.user_id == actor_user_id:
            raise TeamError("you cannot remove yourself from the team", status_code=409)
        if member.role == UserRole.DEVELOPER_ADMIN:
            await self._assert_not_last_admin(developer_id, member.id)

        user_id = member.user_id
        await self.session.delete(member)
        await self.session.flush()
        await self._sync_platform_role(user_id)
        await self.session.commit()
        return member

    async def _assert_not_last_admin(self, developer_id: int, member_id: int) -> None:
        if await self.members.count_admins(developer_id, excluding_id=member_id) == 0:
            raise TeamError(
                "this is the only administrator — promote someone else first",
                status_code=409,
            )

    async def _sync_platform_role(self, user_id: int) -> None:
        """Keep ``users.role`` consistent with what memberships actually grant.

        The platform-level column is a coarse summary of the scoped rows; left
        unmaintained it becomes a stale claim of privilege on an account that
        no longer holds any. Platform admins are never touched — their role
        does not come from a membership.
        """
        user = await self.users.get_with_memberships(user_id)
        if user is None or user.role == UserRole.PLATFORM_ADMIN:
            return
        roles = {m.role for m in user.memberships}
        if UserRole.DEVELOPER_ADMIN in roles:
            user.role = UserRole.DEVELOPER_ADMIN
        elif UserRole.DEVELOPER_SALES in roles:
            user.role = UserRole.DEVELOPER_SALES
        else:
            user.role = UserRole.USER

    # ── invitations ─────────────────────────────────────────────
    async def pending_invitations(self, developer_id: int) -> list[DeveloperInvitation]:
        return await self.invitations.pending_for_developer(developer_id)

    async def inviter_emails(self, invitations: list[DeveloperInvitation]) -> dict[int, str]:
        """One query for the "invited by" column, rather than one per row."""
        ids = {inv.invited_by_id for inv in invitations if inv.invited_by_id}
        if not ids:
            return {}
        rows = (
            await self.session.execute(select(User.id, User.email).where(User.id.in_(ids)))
        ).all()
        return {int(uid): email for uid, email in rows}

    async def invite(
        self, developer_id: int, *, email: str, role: UserRole, invited_by_id: int
    ) -> tuple[DeveloperInvitation, str]:
        if role not in TENANT_ROLES:
            raise TeamError("role must be developer_admin or developer_sales", status_code=422)
        if await self.developers.get(developer_id) is None:
            raise TeamError("developer not found", status_code=404)

        email = email.lower().strip()
        existing = await self.users.get_by_email(email)
        if existing and await self.members.membership(existing.id, developer_id):
            raise TeamError("that person is already on the team", status_code=409)
        if await self.invitations.pending_for_email(developer_id, email):
            raise TeamError(
                "an invitation for that address is already pending — reissue or revoke it",
                status_code=409,
            )

        token, token_hash = generate_reset_token()
        invitation = DeveloperInvitation(
            developer_id=developer_id,
            email=email,
            role=role,
            token_hash=token_hash,
            expires_at=self._expiry(),
            invited_by_id=invited_by_id,
        )
        await self.invitations.add(invitation)
        await self.session.commit()
        return invitation, token

    async def revoke_invitation(
        self, developer_id: int, invitation_id: int
    ) -> DeveloperInvitation:
        invitation = await self._pending_invitation(developer_id, invitation_id)
        invitation.revoked_at = _dt.datetime.now(_dt.timezone.utc)
        await self.session.commit()
        return invitation

    async def reissue_invitation(
        self, developer_id: int, invitation_id: int
    ) -> tuple[DeveloperInvitation, str]:
        """Mint a fresh token for a pending invitation, invalidating the old one.

        This is how a lost link is recovered. It is deliberately not a "show me
        that link again" — the stored hash makes that impossible — so a link
        that escaped can always be replaced rather than merely re-sent.
        """
        invitation = await self._pending_invitation(developer_id, invitation_id)
        token, token_hash = generate_reset_token()
        invitation.token_hash = token_hash
        invitation.expires_at = self._expiry()
        await self.session.commit()
        return invitation, token

    async def _pending_invitation(
        self, developer_id: int, invitation_id: int
    ) -> DeveloperInvitation:
        invitation = await self.invitations.get(invitation_id)
        if invitation is None or invitation.developer_id != developer_id:
            raise TeamError("invitation not found", status_code=404)
        if not invitation.is_pending:
            raise TeamError("that invitation is no longer pending", status_code=409)
        return invitation

    @staticmethod
    def _expiry() -> _dt.datetime:
        days = get_settings().INVITATION_EXPIRE_DAYS
        return _dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(days=days)

    # ── the invitee's side (unauthenticated) ────────────────────
    async def lookup(self, token: str) -> DeveloperInvitation:
        """Resolve a raw token to a live invitation, or refuse.

        Every rejection is the same 404: a probe must not be able to tell a
        never-existed token from a revoked, spent, or expired one (§14).
        """
        invitation = await self.invitations.by_token_hash(hash_reset_token(token))
        if invitation is None or not invitation.is_pending:
            raise TeamError("this invitation link is not valid", status_code=404)
        return invitation

    async def accept(
        self,
        token: str,
        *,
        current_user: User | None,
        password: str | None,
        full_name: str | None,
    ) -> tuple[User, DeveloperMember]:
        invitation = await self.lookup(token)
        existing = await self.users.get_by_email(invitation.email)

        if existing is not None:
            # The link says which tenant. It does not authorise touching an
            # account that is not the bearer's.
            if current_user is None or current_user.id != existing.id:
                raise TeamError(
                    f"sign in as {invitation.email} to accept this invitation",
                    status_code=401,
                )
            if not existing.is_active:
                raise TeamError("account disabled", status_code=403)
            user = existing
        else:
            if not password:
                raise TeamError("a password is required to create your account", status_code=422)
            user = User(
                email=invitation.email,
                password_hash=hash_password(password),
                full_name=full_name,
                role=invitation.role,
            )
            await self.users.add(user)

        member = await self.members.membership(user.id, invitation.developer_id)
        if member is None:
            member = DeveloperMember(
                user_id=user.id, developer_id=invitation.developer_id, role=invitation.role
            )
            await self.members.add(member)

        invitation.accepted_at = _dt.datetime.now(_dt.timezone.utc)
        invitation.accepted_by_id = user.id
        await self.session.flush()
        await self._sync_platform_role(user.id)
        await self.session.commit()

        refreshed = await self.users.get_with_memberships(user.id)
        return (refreshed or user), member
