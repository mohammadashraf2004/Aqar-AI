"""Voice endpoints (spec §24–34; security spec §6–7, §80).

Client-to-server: the browser holds the Gemini Live WebSocket using a
short-TTL **ephemeral token** minted here. Gemini's function calls are relayed
back to ``/voice/tool-call``, executed by the SAME tool layer the text agents
use, and the results streamed back to Gemini. The API key never leaves the
backend.

Every route below the config endpoint requires authentication. ``session_id``
comes from the client and is treated as a claim, not a credential: the service
verifies the session belongs to the caller before touching it (§80).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from api.dependencies.auth import CurrentUser, DbSession
from core import audit
from core.config import get_settings
from core.ratelimit import client_ip, rate_limit
from services.voice.service import GeminiLiveService, VoiceAccessError
from tools.context import Principal
from voice.gemini_live import VoiceUnavailableError

router = APIRouter(prefix="/voice", tags=["voice"])

_SESSION_ID = Field(max_length=64, pattern=r"^[A-Za-z0-9._-]+$")


class TokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")
    language: str = Field(default="ar", pattern="^(ar|en)$")


class ToolCallRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = _SESSION_ID
    # Tool name is validated against the registry, not by pattern, but bound
    # the length so a pathological value never reaches a log line.
    name: str = Field(max_length=64, pattern=r"^[a-z_][a-z0-9_]*$")
    args: dict = Field(default_factory=dict)


class TranscriptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = _SESSION_ID
    role: str = Field(pattern="^(user|assistant)$")
    text: str = Field(min_length=1, max_length=8000)


class ResumptionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = _SESSION_ID
    handle: str | None = Field(default=None, max_length=512)


class EndSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = _SESSION_ID
    reason: str = Field(default="client", max_length=64, pattern=r"^[a-z_]+$")


def _fail(exc: VoiceAccessError) -> HTTPException:
    return HTTPException(exc.status_code, str(exc))


@router.get("/config")
async def voice_config() -> dict:
    """Non-secret client config. Never returns the API key."""
    s = get_settings()
    return {
        "model": s.GEMINI_LIVE_MODEL,
        "voice": s.GEMINI_LIVE_VOICE,
        "input_sample_rate": s.GEMINI_LIVE_INPUT_SAMPLE_RATE,
        "output_sample_rate": s.GEMINI_LIVE_OUTPUT_SAMPLE_RATE,
        "ephemeral_token_ttl": s.GEMINI_LIVE_EPHEMERAL_TOKEN_TTL,
        "max_session_seconds": s.VOICE_MAX_SESSION_SECONDS,
        "store_transcripts": s.VOICE_STORE_TRANSCRIPTS,
        "enabled": s.GEMINI_API_KEY is not None,
    }


@router.post(
    "/token",
    dependencies=[Depends(rate_limit("voice_token", "RATE_LIMIT_VOICE_TOKEN"))],
)
async def voice_token(
    body: TokenRequest, request: Request, session: DbSession, user: CurrentUser
) -> dict:
    """Authenticated. Mints a single-use, short-lived Gemini Live token.

    Rate limited on top of the per-user concurrency and daily caps enforced in
    the service, because each mint is a billable upstream session (§7).
    """
    svc = GeminiLiveService(session, app=request.app)
    try:
        result = await svc.create_session_token(
            user_id=user.id,
            session_id=body.session_id,
            language=body.language,
            principal=Principal.from_user(user),
            ip=client_ip(request),
        )
    except VoiceAccessError as exc:
        raise _fail(exc) from exc
    except VoiceUnavailableError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    await audit.record(
        audit.VOICE_SESSION_STARTED,
        actor_id=user.id,
        actor_role=user.role,
        resource_type="voice_session",
        resource_id=result["session_id"],
        request=request,
    )
    return result


@router.post("/tool-call", dependencies=[Depends(rate_limit("ai", "RATE_LIMIT_AI"))])
async def voice_tool_call(
    body: ToolCallRequest, request: Request, session: DbSession, user: CurrentUser
) -> dict:
    svc = GeminiLiveService(session, app=request.app)
    try:
        result = await svc.execute_tool(
            user_id=user.id,
            session_id=body.session_id,
            name=body.name,
            args=body.args,
            principal=Principal.from_user(user),
        )
    except VoiceAccessError as exc:
        raise _fail(exc) from exc
    return {"name": body.name, "result": result}


@router.post("/transcript", status_code=204)
async def voice_transcript(
    body: TranscriptRequest, request: Request, session: DbSession, user: CurrentUser
) -> Response:
    svc = GeminiLiveService(session, app=request.app)
    try:
        await svc.append_transcript(
            session_id=body.session_id, user_id=user.id, role=body.role, text=body.text
        )
    except VoiceAccessError as exc:
        raise _fail(exc) from exc
    return Response(status_code=204)


@router.post("/resumption", status_code=204)
async def voice_resumption(
    body: ResumptionRequest, request: Request, session: DbSession, user: CurrentUser
) -> Response:
    svc = GeminiLiveService(session, app=request.app)
    try:
        await svc.save_resumption_handle(
            session_id=body.session_id, user_id=user.id, handle=body.handle
        )
    except VoiceAccessError as exc:
        raise _fail(exc) from exc
    return Response(status_code=204)


@router.post("/end", status_code=204)
async def voice_end(
    body: EndSessionRequest, request: Request, session: DbSession, user: CurrentUser
) -> Response:
    """Close a session and release its concurrency slot (§7).

    Clients should call this on hang-up. Sessions that never do are retired by
    the duration cap on the next mint, so a missed call costs a slot for at
    most ``VOICE_MAX_SESSION_SECONDS``.
    """
    svc = GeminiLiveService(session, app=request.app)
    try:
        await svc.end_session(session_id=body.session_id, user_id=user.id, reason=body.reason)
    except VoiceAccessError as exc:
        raise _fail(exc) from exc
    await audit.record(
        audit.VOICE_SESSION_ENDED,
        actor_id=user.id,
        actor_role=user.role,
        resource_type="voice_session",
        resource_id=body.session_id,
        request=request,
        reason=body.reason,
    )
    return Response(status_code=204)
