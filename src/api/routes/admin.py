from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr

from api.dependencies.auth import DbSession, require_platform_admin
from core.enums import UserRole
from models.db_schemes.user import User
from schemas.auth import MembershipOut
from schemas.developer import DeveloperCreate, DeveloperOut
from services.admin.service import AdminError, AdminService

router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_platform_admin)]
)

AdminUser = Annotated[User, Depends(require_platform_admin)]


class MemberAddRequest(BaseModel):
    email: EmailStr
    role: UserRole = UserRole.DEVELOPER_ADMIN


@router.post("/developers", response_model=DeveloperOut, status_code=201)
async def create_developer(data: DeveloperCreate, session: DbSession) -> DeveloperOut:
    try:
        dev = await AdminService(session).create_developer(data)
    except AdminError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    return DeveloperOut.model_validate(dev)


@router.post("/developers/{developer_id}/members", response_model=MembershipOut, status_code=201)
async def add_member(
    developer_id: int, data: MemberAddRequest, session: DbSession
) -> MembershipOut:
    try:
        member = await AdminService(session).add_member(
            developer_id, email=data.email, role=data.role
        )
    except AdminError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    return MembershipOut.model_validate(member)
