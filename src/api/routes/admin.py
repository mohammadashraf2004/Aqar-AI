"""Platform administration (security spec §64).

Every route requires ``PLATFORM_ADMIN``, carries a tighter rate limit than the
rest of the API, and is audited — these are the highest-privilege operations in
the system, and the ones whose misuse is hardest to notice after the fact.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ConfigDict, EmailStr

from api.dependencies.auth import DbSession, require_platform_admin
from core import audit
from core.enums import UserRole
from core.ratelimit import rate_limit
from models.db_schemes.user import User
from schemas.auth import MembershipOut
from schemas.common import StrictModel
from schemas.developer import DeveloperCreate, DeveloperOut
from services.admin.service import AdminError, AdminService

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[
        Depends(require_platform_admin),
        Depends(rate_limit("admin", "RATE_LIMIT_ADMIN")),
    ],
)

AdminUser = Annotated[User, Depends(require_platform_admin)]


class MemberAddRequest(StrictModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    # Platform admin is deliberately not grantable through this route: a
    # developer membership scopes someone to one tenant, and escalating to
    # platform-wide access should not share an endpoint with it (§12, §17).
    role: UserRole = UserRole.DEVELOPER_ADMIN


@router.post("/developers", response_model=DeveloperOut, status_code=201)
async def create_developer(
    data: DeveloperCreate, session: DbSession, request: Request, admin: AdminUser
) -> DeveloperOut:
    try:
        dev = await AdminService(session).create_developer(data)
    except AdminError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    await audit.record(
        audit.ADMIN_CREATED_DEVELOPER, actor_id=admin.id, actor_role=admin.role,
        developer_id=dev.id, resource_type="developer", resource_id=dev.id,
        request=request,
    )
    return DeveloperOut.model_validate(dev)


@router.post("/developers/{developer_id}/members", response_model=MembershipOut, status_code=201)
async def add_member(
    developer_id: int,
    data: MemberAddRequest,
    session: DbSession,
    request: Request,
    admin: AdminUser,
) -> MembershipOut:
    """Grant a user access to a developer's tenant.

    A permission change is exactly the kind of action that has to be
    reconstructable months later, so it is audited with actor, target and the
    role granted (§57).
    """
    if data.role == UserRole.PLATFORM_ADMIN:
        raise HTTPException(422, "platform admin is not a developer membership role")
    try:
        member = await AdminService(session).add_member(
            developer_id, email=data.email, role=data.role
        )
    except AdminError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    await audit.record(
        audit.ADMIN_CHANGED_PERMISSION, actor_id=admin.id, actor_role=admin.role,
        developer_id=developer_id, resource_type="developer_member",
        resource_id=member.id, request=request,
        granted_role=data.role.value, target_user_id=member.user_id,
    )
    return MembershipOut.model_validate(member)
