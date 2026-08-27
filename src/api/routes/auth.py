from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm

from api.dependencies.auth import CurrentUser, DbSession
from schemas.auth import LoginRequest, RefreshRequest, RegisterRequest, TokenPair, UserOut
from services.auth.service import AuthError, AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=201)
async def register(data: RegisterRequest, session: DbSession) -> UserOut:
    try:
        user = await AuthService(session).register(data)
    except AuthError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    return UserOut.model_validate(user)


@router.post("/login", response_model=TokenPair)
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], session: DbSession
) -> TokenPair:
    """OAuth2 password flow: ``username`` field carries the email."""
    svc = AuthService(session)
    try:
        user = await svc.authenticate(form.username, form.password)
    except AuthError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    return svc.issue_tokens(user)


@router.post("/login/json", response_model=TokenPair)
async def login_json(data: LoginRequest, session: DbSession) -> TokenPair:
    svc = AuthService(session)
    try:
        user = await svc.authenticate(data.email, data.password)
    except AuthError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    return svc.issue_tokens(user)


@router.post("/refresh", response_model=TokenPair)
async def refresh(data: RefreshRequest, session: DbSession) -> TokenPair:
    try:
        return await AuthService(session).refresh(data.refresh_token)
    except AuthError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
