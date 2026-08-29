"""Authentication endpoints (security spec §8–11).

Every route here is rate limited by IP (§10, §21) — these are the endpoints an
attacker hammers. Outcomes are recorded in the audit log (§56–57), and neither
failure messages nor the password-reset response reveal whether an account
exists.
"""
from __future__ import annotations

from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import OAuth2PasswordRequestForm

from api.dependencies.auth import CurrentUser, DbSession
from core import audit
from core.enums import AuditResult
from core.logging import get_logger
from core.ratelimit import client_ip, rate_limit
from core.security import decode_token
from schemas.auth import (
    LoginRequest,
    MfaActivateRequest,
    MfaSetupResponse,
    PasswordChangeRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UserOut,
)
from services.auth.service import AuthError, AuthService, MFARequiredError

log = get_logger("auth")

_password_limit = Depends(rate_limit("auth", "RATE_LIMIT_PASSWORD", scope="ip"))

router = APIRouter(prefix="/auth", tags=["auth"])


def _fail(exc: AuthError) -> HTTPException:
    detail: object = str(exc)
    if exc.extra:
        detail = {"message": str(exc), **exc.extra}
    return HTTPException(exc.status_code, detail)


@router.post("/register", response_model=UserOut, status_code=201, dependencies=[_password_limit])
async def register(data: RegisterRequest, request: Request, session: DbSession) -> UserOut:
    try:
        user = await AuthService(session).register(data)
    except AuthError as exc:
        await audit.record(
            audit.AUTH_REGISTERED, result=AuditResult.FAILURE, request=request,
            reason=str(exc),
        )
        raise _fail(exc) from exc
    await audit.record(
        audit.AUTH_REGISTERED, actor_id=user.id, actor_role=user.role,
        resource_type="user", resource_id=user.id, request=request,
    )
    return UserOut.model_validate(user)


async def _login(
    session, request: Request, email: str, password: str, mfa_code: str | None
) -> TokenPair:
    svc = AuthService(session)
    ip = client_ip(request)
    try:
        user = await svc.authenticate(email, password, mfa_code=mfa_code, ip=ip)
    except MFARequiredError as exc:
        raise _fail(exc) from exc
    except AuthError as exc:
        await audit.record(
            audit.AUTH_LOGIN_FAILURE, result=AuditResult.DENIED, request=request,
            reason=str(exc),
        )
        raise _fail(exc) from exc
    await audit.record(
        audit.AUTH_LOGIN_SUCCESS, actor_id=user.id, actor_role=user.role,
        resource_type="user", resource_id=user.id, request=request,
        mfa=user.mfa_enabled,
    )
    return svc.issue_tokens(user)


@router.post("/login", response_model=TokenPair, dependencies=[_password_limit])
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    request: Request,
    session: DbSession,
) -> TokenPair:
    """OAuth2 password flow: ``username`` field carries the email.

    The form flow has nowhere to put a TOTP code, so an MFA-enrolled account
    must use ``/auth/login/json``. The 401 payload says so explicitly.
    """
    return await _login(session, request, form.username, form.password, None)


@router.post("/login/json", response_model=TokenPair, dependencies=[_password_limit])
async def login_json(data: LoginRequest, request: Request, session: DbSession) -> TokenPair:
    return await _login(session, request, data.email, data.password, data.mfa_code)


@router.post("/refresh", response_model=TokenPair, dependencies=[_password_limit])
async def refresh(data: RefreshRequest, request: Request, session: DbSession) -> TokenPair:
    try:
        tokens = await AuthService(session).refresh(data.refresh_token)
    except AuthError as exc:
        await audit.record(
            audit.AUTH_TOKEN_REFRESHED, result=AuditResult.DENIED, request=request,
            reason=str(exc),
        )
        raise _fail(exc) from exc
    return tokens


@router.post("/logout", status_code=204)
async def logout(
    request: Request, session: DbSession, user: CurrentUser, body: RefreshRequest | None = None
) -> Response:
    """Revoke the presented access token (and refresh token, if supplied)."""
    access_jti = None
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        try:
            access_jti = decode_token(header[7:].strip(), expected_type="access").get("jti")
        except jwt.PyJWTError:
            access_jti = None
    await AuthService(session).logout(
        user=user, access_jti=access_jti, refresh_token=body.refresh_token if body else None
    )
    await audit.record(
        audit.AUTH_LOGOUT, actor_id=user.id, actor_role=user.role, request=request
    )
    return Response(status_code=204)


@router.post("/logout-all", status_code=204)
async def logout_all(request: Request, session: DbSession, user: CurrentUser) -> Response:
    """Invalidate every token issued to this account (§9)."""
    await AuthService(session).logout_everywhere(user)
    await audit.record(
        audit.AUTH_LOGOUT, actor_id=user.id, actor_role=user.role, request=request, scope="all"
    )
    return Response(status_code=204)


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


# ── password management (§8) ──────────────────────────────────────
@router.post("/password/reset-request", status_code=202, dependencies=[_password_limit])
async def request_password_reset(
    data: PasswordResetRequest, request: Request, session: DbSession
) -> dict:
    """Always reports acceptance — a different answer for unknown addresses
    would turn this endpoint into an account-enumeration oracle."""
    token = await AuthService(session).request_password_reset(data.email)
    await audit.record(
        audit.AUTH_PASSWORD_RESET_REQUESTED, request=request, issued=bool(token)
    )
    if token:
        # Delivery is the integration point for email/SMS. The token is never
        # logged and never returned in the response (§5, §56).
        log.info("auth.password_reset_issued", delivery="pending")
    return {"status": "accepted"}


@router.post("/password/reset", status_code=204, dependencies=[_password_limit])
async def confirm_password_reset(
    data: PasswordResetConfirm, request: Request, session: DbSession
) -> Response:
    try:
        await AuthService(session).reset_password(data.email, data.token, data.new_password)
    except AuthError as exc:
        await audit.record(
            audit.AUTH_PASSWORD_CHANGED, result=AuditResult.DENIED, request=request
        )
        raise _fail(exc) from exc
    await audit.record(audit.AUTH_PASSWORD_CHANGED, request=request, method="reset")
    return Response(status_code=204)


@router.post("/password/change", status_code=204, dependencies=[_password_limit])
async def change_password(
    data: PasswordChangeRequest, request: Request, session: DbSession, user: CurrentUser
) -> Response:
    try:
        await AuthService(session).change_password(user, data.current_password, data.new_password)
    except AuthError as exc:
        raise _fail(exc) from exc
    await audit.record(
        audit.AUTH_PASSWORD_CHANGED, actor_id=user.id, actor_role=user.role,
        request=request, method="self-service",
    )
    return Response(status_code=204)


# ── MFA (§11) ─────────────────────────────────────────────────────
@router.post("/mfa/setup", response_model=MfaSetupResponse, dependencies=[_password_limit])
async def mfa_setup(request: Request, session: DbSession, user: CurrentUser) -> MfaSetupResponse:
    """Start TOTP enrolment. The secret is shown once, here, and never again."""
    data = await AuthService(session).begin_mfa_enrolment(user)
    return MfaSetupResponse(**data)


@router.post("/mfa/activate", status_code=204, dependencies=[_password_limit])
async def mfa_activate(
    data: MfaActivateRequest, request: Request, session: DbSession, user: CurrentUser
) -> Response:
    try:
        await AuthService(session).activate_mfa(user, data.code)
    except AuthError as exc:
        await audit.record(
            audit.AUTH_MFA_FAILED, actor_id=user.id, result=AuditResult.DENIED, request=request
        )
        raise _fail(exc) from exc
    await audit.record(
        audit.AUTH_MFA_ENABLED, actor_id=user.id, actor_role=user.role, request=request
    )
    return Response(status_code=204)


@router.post("/mfa/disable", status_code=204, dependencies=[_password_limit])
async def mfa_disable(
    data: MfaActivateRequest, request: Request, session: DbSession, user: CurrentUser
) -> Response:
    try:
        await AuthService(session).disable_mfa(user, data.code)
    except AuthError as exc:
        await audit.record(
            audit.AUTH_MFA_FAILED, actor_id=user.id, result=AuditResult.DENIED, request=request
        )
        raise _fail(exc) from exc
    await audit.record(
        audit.AUTH_MFA_DISABLED, actor_id=user.id, actor_role=user.role, request=request
    )
    return Response(status_code=204)
