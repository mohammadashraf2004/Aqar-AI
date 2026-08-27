"""Voice endpoints (spec §24–34).

Client-to-server: the browser holds the Gemini Live WebSocket using a
short-TTL **ephemeral token** minted here. Gemini's function calls are relayed
back to ``/voice/tool-call``, executed by the SAME tool layer the text agents
use, and the results streamed back to Gemini. The API key never leaves the
backend.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from api.dependencies.auth import CurrentUser, DbSession, OptionalUser
from core.config import get_settings
from services.voice.service import GeminiLiveService
from voice.gemini_live import VoiceUnavailableError

router = APIRouter(prefix="/voice", tags=["voice"])


class TokenRequest(BaseModel):
    session_id: str | None = None
    language: str = Field(default="ar", pattern="^(ar|en)$")


class ToolCallRequest(BaseModel):
    session_id: str
    name: str
    args: dict = Field(default_factory=dict)


class TranscriptRequest(BaseModel):
    session_id: str
    role: str = Field(pattern="^(user|assistant)$")
    text: str = Field(min_length=1, max_length=8000)


class ResumptionRequest(BaseModel):
    session_id: str
    handle: str | None = None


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
        "store_transcripts": s.VOICE_STORE_TRANSCRIPTS,
        "enabled": s.GEMINI_API_KEY is not None,
    }


@router.post("/token")
async def voice_token(
    body: TokenRequest, request: Request, session: DbSession, user: CurrentUser
) -> dict:
    """Authenticated. Mints a single-use, short-lived Gemini Live token."""
    svc = GeminiLiveService(session, app=request.app)
    try:
        return await svc.create_session_token(
            user_id=user.id, session_id=body.session_id, language=body.language
        )
    except VoiceUnavailableError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@router.post("/tool-call")
async def voice_tool_call(
    body: ToolCallRequest, request: Request, session: DbSession, user: OptionalUser
) -> dict:
    svc = GeminiLiveService(session, app=request.app)
    result = await svc.execute_tool(
        user_id=user.id if user else None,
        session_id=body.session_id,
        name=body.name,
        args=body.args,
    )
    return {"name": body.name, "result": result}


@router.post("/transcript", status_code=204)
async def voice_transcript(
    body: TranscriptRequest, request: Request, session: DbSession, user: OptionalUser
):
    from fastapi import Response

    svc = GeminiLiveService(session, app=request.app)
    await svc.append_transcript(
        session_id=body.session_id,
        user_id=user.id if user else None,
        role=body.role,
        text=body.text,
    )
    return Response(status_code=204)


@router.post("/resumption", status_code=204)
async def voice_resumption(
    body: ResumptionRequest, request: Request, session: DbSession, user: OptionalUser
):
    from fastapi import Response

    svc = GeminiLiveService(session, app=request.app)
    await svc.save_resumption_handle(session_id=body.session_id, handle=body.handle)
    return Response(status_code=204)
