"""Accepting a team invitation — the invitee's side (security spec §8, §10, §14).

These two routes are the only unauthenticated part of team management, and the
only ones that take an invitation token. Three things they are careful about:

* the token arrives in the **body**, never the path or query string, so it does
  not land in access logs, proxy logs or a ``Referer`` header (§5, §56);
* every rejection is the same 404 — a probe cannot distinguish a token that
  never existed from one that was revoked, spent, or has expired (§14);
* both are rate limited by IP, like every other credential-bearing endpoint
  (§10, §21).

Accepting returns a token pair, so someone who has just created their account
lands in the portal already signed in rather than at a login form.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from api.dependencies.auth import DbSession, OptionalUser
from core import audit
from core.enums import AuditResult
from core.ratelimit import rate_limit
from schemas.auth import TokenPair
from schemas.team import InvitationAccept, InvitationPreview, InvitationTokenRequest
from services.auth.service import AuthService
from services.developer.members import TeamError, TeamService

router = APIRouter(prefix="/invitations", tags=["invitations"])

_public_limit = Depends(rate_limit("invitation", "RATE_LIMIT_PUBLIC", scope="ip"))
_accept_limit = Depends(rate_limit("invitation_accept", "RATE_LIMIT_PASSWORD", scope="ip"))


@router.post("/preview", response_model=InvitationPreview, dependencies=[_public_limit])
async def preview_invitation(
    body: InvitationTokenRequest, session: DbSession
) -> InvitationPreview:
    """What the invitee is told before committing to anything.

    Deliberately thin: the organisation's name, the address the invitation
    binds to, the role it grants, and whether that address already has an
    account. Nothing about the tenant's size, members or inventory — this is an
    anonymous endpoint.
    """
    svc = TeamService(session)
    try:
        invitation = await svc.lookup(body.token)
    except TeamError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    return InvitationPreview(
        developer_name=invitation.developer.name,
        email=invitation.email,
        role=invitation.role,
        expires_at=invitation.expires_at,
        account_exists=await svc.users.email_exists(invitation.email),
    )


@router.post("/accept", response_model=TokenPair, dependencies=[_accept_limit])
async def accept_invitation(
    body: InvitationAccept,
    request: Request,
    session: DbSession,
    current_user: OptionalUser,
) -> TokenPair:
    """Take up an invitation, creating the account if the address has none.

    ``current_user`` is optional because the common case is a brand-new
    colleague who cannot yet authenticate. When the invited address *does*
    already have an account, the service requires the caller to be signed in as
    it — the link chooses a tenant, it does not confer the right to modify
    someone else's account.
    """
    svc = TeamService(session)
    try:
        user, member = await svc.accept(
            body.token,
            current_user=current_user,
            password=body.password,
            full_name=body.full_name,
        )
    except TeamError as exc:
        await audit.record(
            audit.DEVELOPER_ACCEPTED_INVITE, result=AuditResult.DENIED,
            request=request, reason=str(exc),
        )
        raise HTTPException(exc.status_code, str(exc)) from exc

    await audit.record(
        audit.DEVELOPER_ACCEPTED_INVITE, actor_id=user.id, actor_role=user.role,
        developer_id=member.developer_id, resource_type="developer_member",
        resource_id=member.id, request=request, granted_role=member.role.value,
    )
    return AuthService(session).issue_tokens(user)
