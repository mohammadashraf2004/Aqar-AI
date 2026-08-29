"""Thin wrapper over the google-genai SDK for Gemini Live (spec §26).

Isolated so the SDK surface lives in one place. Two things the backend owns:
  * minting a short-TTL **ephemeral token** (the browser never sees the API key);
  * building the Live **session config** (model, voice, transcription,
    resumption, tool declarations).

The browser holds the Live WebSocket (client-to-server, spec §26); it relays
Gemini's function calls to ``POST /api/v1/voice/tool-call`` and streams the
results back. Business logic stays server-side via ``tools.registry``.
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass

from core.config import get_settings


class VoiceUnavailableError(Exception):
    """Raised when Gemini Live cannot be used (no key / SDK too old)."""

    def __init__(self, message: str, *, status_code: int = 503) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass
class EphemeralToken:
    token: str
    expires_at: str  # ISO-8601 UTC
    model: str
    session_id: str


def _client():
    s = get_settings()
    if not s.GEMINI_API_KEY:
        raise VoiceUnavailableError("GEMINI_API_KEY is not configured")
    try:
        from google import genai
    except ImportError as exc:  # pragma: no cover
        raise VoiceUnavailableError("google-genai SDK not installed") from exc
    return genai.Client(api_key=s.GEMINI_API_KEY.get_secret_value())


def mint_ephemeral_token(
    *, session_id: str, uses: int = 1, live_config: dict | None = None
) -> EphemeralToken:
    """Create a single-use, short-lived token scoped to the Live session.

    Requires a google-genai version exposing ``client.auth_tokens.create``.

    ``live_config`` is the session config from :func:`live_session_config`, and
    passing it is **not optional in practice**. An ephemeral token carries
    ``live_connect_constraints``, and those constraints — not the config the
    client sends — decide the session. A token minted with only the model
    negotiated the API default of TEXT, and the Live model then refused the
    connection outright:

        APIError 1007: The requested combination of response modalities (TEXT)
        is not supported by the model

    which reached the app as an unexplained "lost the voice connection". Bake
    the config into the token and the constraint and the client agree by
    construction.
    """
    s = get_settings()
    client = _client()
    now = _dt.datetime.now(_dt.timezone.utc)
    expire = now + _dt.timedelta(seconds=s.GEMINI_LIVE_EPHEMERAL_TOKEN_TTL)

    auth_tokens = getattr(client, "auth_tokens", None)
    if auth_tokens is None or not hasattr(auth_tokens, "create"):  # pragma: no cover
        raise VoiceUnavailableError(
            "installed google-genai does not support ephemeral tokens; "
            "upgrade the SDK (never ship the API key to the browser)",
            status_code=501,
        )

    try:
        from google.genai import types

        # `model` lives on the constraint itself, not inside its config.
        constraint_config = {k: v for k, v in (live_config or {}).items() if k != "model"}
        cfg = types.CreateAuthTokenConfig(
            uses=uses,
            expire_time=expire,
            new_session_expire_time=now + _dt.timedelta(seconds=min(60, s.GEMINI_LIVE_EPHEMERAL_TOKEN_TTL)),
            live_connect_constraints=types.LiveConnectConstraints(
                model=s.GEMINI_LIVE_MODEL,
                config=types.LiveConnectConfig(**constraint_config) if constraint_config else None,
            ),
            http_options=types.HttpOptions(api_version="v1alpha"),
        )
        tok = auth_tokens.create(config=cfg)
    except Exception as exc:  # noqa: BLE001  # pragma: no cover
        raise VoiceUnavailableError(f"could not mint ephemeral token: {exc}") from exc

    return EphemeralToken(
        token=getattr(tok, "name", None) or getattr(tok, "token", ""),
        expires_at=expire.isoformat(),
        model=s.GEMINI_LIVE_MODEL,
        session_id=session_id,
    )


def live_session_config(*, system_instruction: str, tool_declarations: list[dict]) -> dict:
    """The config the frontend passes to ``client.aio.live.connect(...)``.

    Returned as a plain dict so it is JSON-serialisable for the token response;
    the browser maps it onto the SDK's ``LiveConnectConfig``.
    """
    s = get_settings()
    return {
        "model": s.GEMINI_LIVE_MODEL,
        "response_modalities": ["AUDIO"],
        "speech_config": {"voice_config": {"prebuilt_voice_config": {"voice_name": s.GEMINI_LIVE_VOICE}}},
        "system_instruction": system_instruction,
        "tools": [{"function_declarations": tool_declarations}],
        "input_audio_transcription": {},
        "output_audio_transcription": {},
        "session_resumption": {},
        "realtime_input_config": {"automatic_activity_detection": {}},
    }
