from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field

from core.enums import Language, UserRole
from schemas.common import ORMModel


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=32)
    locale: Language = Language.AR


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class MembershipOut(ORMModel):
    developer_id: int
    role: UserRole


class UserOut(ORMModel):
    id: int
    email: str
    full_name: str | None
    phone: str | None
    locale: Language
    role: UserRole
    is_active: bool
    memberships: list[MembershipOut] = []
