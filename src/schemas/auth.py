from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from core.enums import Language, UserRole
from schemas.common import ORMModel

# Request bodies reject unknown keys. Silently ignoring an unexpected field is
# how mass-assignment bugs hide: a client sending ``{"role": "platform_admin"}``
# should be told no, not quietly served (security spec §16–17).
_STRICT = ConfigDict(extra="forbid")

# Long enough to matter, short enough that argon2 does not become the DoS
# (a 1 MB "password" would otherwise be hashed on every attempt).
PASSWORD = Field(min_length=12, max_length=128)


class RegisterRequest(BaseModel):
    model_config = _STRICT

    email: EmailStr
    password: str = PASSWORD
    full_name: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=32)
    locale: Language = Language.AR
    # Note what is absent: role, developer_id, is_active. Those are decided by
    # the backend and can never be proposed by a registrant (§17).


class LoginRequest(BaseModel):
    model_config = _STRICT

    email: EmailStr
    password: str = Field(max_length=128)
    mfa_code: str | None = Field(default=None, max_length=8, pattern=r"^[0-9]{6,8}$")


class RefreshRequest(BaseModel):
    model_config = _STRICT

    refresh_token: str = Field(max_length=4096)


class PasswordResetRequest(BaseModel):
    model_config = _STRICT

    email: EmailStr


class PasswordResetConfirm(BaseModel):
    model_config = _STRICT

    email: EmailStr
    token: str = Field(min_length=16, max_length=256)
    new_password: str = PASSWORD


class PasswordChangeRequest(BaseModel):
    model_config = _STRICT

    current_password: str = Field(max_length=128)
    new_password: str = PASSWORD


class MfaSetupResponse(BaseModel):
    """Returned once, at enrolment. The secret is never retrievable again."""

    secret: str
    provisioning_uri: str
    digits: int = 6
    period: int = 30


class MfaActivateRequest(BaseModel):
    model_config = _STRICT

    code: str = Field(min_length=6, max_length=8, pattern=r"^[0-9]{6,8}$")


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class MembershipOut(ORMModel):
    developer_id: int
    role: UserRole


class UserOut(ORMModel):
    """Explicit response shape — never the ORM row (§66).

    ``password_hash``, ``mfa_secret``, ``token_version`` and the reset-token
    columns exist on the model and deliberately do not appear here.
    """

    id: int
    email: str
    full_name: str | None
    phone: str | None
    locale: Language
    role: UserRole
    is_active: bool
    mfa_enabled: bool = False
    memberships: list[MembershipOut] = []
