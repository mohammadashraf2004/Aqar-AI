"""Developer portal — team management (security spec §12, §13, §57).

The tenant boundary is the same one the rest of the portal uses: the path
proposes a ``developer_id``, ``current_developer_id`` decides whether the
authenticated caller may act for it.

Reads and writes are split deliberately. Any member may see who else is on the
team — that is ordinary colleague information, and hiding it helps nobody. Only
``DEVELOPER_ADMIN`` may change the shape of the team, because every route below
that line grants or withdraws access to the tenant's inventory and leads.

Every mutation is audited with actor, target and the role involved: a
permission change is exactly the kind of action someone has to be able to
reconstruct months later (§57).
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from api.dependencies.auth import (
    CurrentUser,
    DbSession,
    current_developer_admin_id,
    current_developer_id,
)
from core import audit
from core.ratelimit import rate_limit
from schemas.team import (
    InvitationCreate,
    InvitationCreated,
    InvitationOut,
    MemberOut,
    MemberRoleUpdate,
)
from services.developer.members import TeamError, TeamService

router = APIRouter(
    prefix="/developer/{developer_id}",
    tags=["team"],
    dependencies=[Depends(rate_limit("team", "RATE_LIMIT_AUTHENTICATED"))],
)

DevId = Annotated[int, Depends(current_developer_id)]
DevAdminId = Annotated[int, Depends(current_developer_admin_id)]


def _fail(exc: TeamError) -> HTTPException:
    return HTTPException(exc.status_code, str(exc))


def _member_out(member) -> MemberOut:
    user = member.user
    return MemberOut(
        id=member.id,
        user_id=member.user_id,
        email=user.email,
        full_name=user.full_name,
        role=member.role,
        is_active=user.is_active,
        joined_at=member.created_at,
    )


def _invitation_out(inv, inviter_emails: dict[int, str]) -> InvitationOut:
    return InvitationOut(
        id=inv.id,
        email=inv.email,
        role=inv.role,
        expires_at=inv.expires_at,
        created_at=inv.created_at,
        invited_by_email=inviter_emails.get(inv.invited_by_id or -1),
    )


# ── roster ────────────────────────────────────────────────────────
@router.get("/members", response_model=list[MemberOut])
async def list_members(developer_id: DevId, session: DbSession) -> list[MemberOut]:
    return [_member_out(m) for m in await TeamService(session).roster(developer_id)]


@router.patch("/members/{member_id}", response_model=MemberOut)
async def change_member_role(
    member_id: int,
    body: MemberRoleUpdate,
    developer_id: DevAdminId,
    session: DbSession,
    request: Request,
    user: CurrentUser,
) -> MemberOut:
    svc = TeamService(session)
    try:
        member = await svc.change_role(
            developer_id, member_id, role=body.role, actor_user_id=user.id
        )
    except TeamError as exc:
        raise _fail(exc) from exc
    await audit.record(
        audit.DEVELOPER_CHANGED_MEMBER_ROLE, actor_id=user.id, actor_role=user.role,
        developer_id=developer_id, resource_type="developer_member", resource_id=member.id,
        request=request, granted_role=body.role.value, target_user_id=member.user_id,
    )
    # Re-read so the response carries the eagerly loaded user.
    rows = {m.id: m for m in await svc.roster(developer_id)}
    return _member_out(rows[member.id])


@router.delete("/members/{member_id}", status_code=204)
async def remove_member(
    member_id: int,
    developer_id: DevAdminId,
    session: DbSession,
    request: Request,
    user: CurrentUser,
) -> Response:
    try:
        member = await TeamService(session).remove_member(
            developer_id, member_id, actor_user_id=user.id
        )
    except TeamError as exc:
        raise _fail(exc) from exc
    await audit.record(
        audit.DEVELOPER_REMOVED_MEMBER, actor_id=user.id, actor_role=user.role,
        developer_id=developer_id, resource_type="developer_member", resource_id=member_id,
        request=request, target_user_id=member.user_id, revoked_role=member.role.value,
    )
    return Response(status_code=204)


# ── invitations ───────────────────────────────────────────────────
@router.get("/invitations", response_model=list[InvitationOut])
async def list_invitations(developer_id: DevAdminId, session: DbSession) -> list[InvitationOut]:
    svc = TeamService(session)
    pending = await svc.pending_invitations(developer_id)
    inviters = await svc.inviter_emails(pending)
    return [_invitation_out(i, inviters) for i in pending]


@router.post("/invitations", response_model=InvitationCreated, status_code=201)
async def create_invitation(
    body: InvitationCreate,
    developer_id: DevAdminId,
    session: DbSession,
    request: Request,
    user: CurrentUser,
) -> InvitationCreated:
    """Issue an invitation and return its link token — once.

    Only the token's hash is stored, so this response is the single copy. The
    portal shows it as a copyable link; ``/invitations/{id}/reissue`` is how a
    lost one is replaced.
    """
    svc = TeamService(session)
    try:
        invitation, token = await svc.invite(
            developer_id, email=body.email, role=body.role, invited_by_id=user.id
        )
    except TeamError as exc:
        raise _fail(exc) from exc
    await audit.record(
        audit.DEVELOPER_INVITED_MEMBER, actor_id=user.id, actor_role=user.role,
        developer_id=developer_id, resource_type="developer_invitation",
        resource_id=invitation.id, request=request,
        invited_email=invitation.email, granted_role=invitation.role.value,
    )
    # The token is returned but never audited or logged — the ledger records
    # that an invitation was issued, not the credential itself (§5, §56).
    return InvitationCreated(
        invitation=_invitation_out(invitation, {user.id: user.email}), token=token
    )


@router.post("/invitations/{invitation_id}/reissue", response_model=InvitationCreated)
async def reissue_invitation(
    invitation_id: int,
    developer_id: DevAdminId,
    session: DbSession,
    request: Request,
    user: CurrentUser,
) -> InvitationCreated:
    svc = TeamService(session)
    try:
        invitation, token = await svc.reissue_invitation(developer_id, invitation_id)
    except TeamError as exc:
        raise _fail(exc) from exc
    await audit.record(
        audit.DEVELOPER_REISSUED_INVITE, actor_id=user.id, actor_role=user.role,
        developer_id=developer_id, resource_type="developer_invitation",
        resource_id=invitation.id, request=request, invited_email=invitation.email,
    )
    inviters = await svc.inviter_emails([invitation])
    return InvitationCreated(invitation=_invitation_out(invitation, inviters), token=token)


@router.delete("/invitations/{invitation_id}", status_code=204)
async def revoke_invitation(
    invitation_id: int,
    developer_id: DevAdminId,
    session: DbSession,
    request: Request,
    user: CurrentUser,
) -> Response:
    try:
        invitation = await TeamService(session).revoke_invitation(developer_id, invitation_id)
    except TeamError as exc:
        raise _fail(exc) from exc
    await audit.record(
        audit.DEVELOPER_REVOKED_INVITE, actor_id=user.id, actor_role=user.role,
        developer_id=developer_id, resource_type="developer_invitation",
        resource_id=invitation.id, request=request, invited_email=invitation.email,
    )
    return Response(status_code=204)
