"""Transport-level hardening middleware (security spec §45–46, §69, §106–107).

Centralised here so no route has to remember to do it:

* :class:`SecurityHeadersMiddleware` — CSP, HSTS, ``X-Content-Type-Options``,
  ``Referrer-Policy``, ``Permissions-Policy``, frame/clickjacking protection,
  and the ``X-Request-ID`` echo.
* :class:`BodySizeLimitMiddleware` — rejects oversized bodies with 413 *before*
  a route reads them, so a 2 GB upload cannot exhaust memory (§35, §69).

This API returns JSON and never renders user content, so the policy is the
strict "deny everything" baseline. The only exception is the interactive docs,
which pull Swagger UI from a CDN and are therefore served (and allowed by CSP)
only outside production.
"""
from __future__ import annotations

import json

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from core.config import get_settings

# API responses are JSON; nothing should ever be loadable, framed or navigated.
CSP_API = (
    "default-src 'none'; "
    "base-uri 'none'; "
    "form-action 'none'; "
    "frame-ancestors 'none'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "sandbox"
)

# Swagger UI needs its CDN bundle + inline bootstrap. Non-production only.
CSP_DOCS = (
    "default-src 'none'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'; "
    "script-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; "
    "style-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; "
    "img-src 'self' data: https://fastapi.tiangolo.com; "
    "connect-src 'self'"
)

_DOC_PATHS = ("/docs", "/redoc", "/openapi.json")

PERMISSIONS_POLICY = (
    "accelerometer=(), autoplay=(), camera=(), display-capture=(), "
    "encrypted-media=(), geolocation=(), gyroscope=(), magnetometer=(), "
    "microphone=(), payment=(), usb=(), interest-cohort=()"
)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        s = get_settings()
        if not s.SECURITY_HEADERS_ENABLED:
            return response

        is_docs = any(request.url.path.startswith(p) for p in _DOC_PATHS)
        response.headers.setdefault(
            "Content-Security-Policy",
            s.CSP_POLICY or (CSP_DOCS if is_docs else CSP_API),
        )
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-site")
        response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
        # Caches must not hand one user's authorized response to another (§78).
        if request.headers.get("authorization"):
            response.headers.setdefault("Cache-Control", "no-store, private")

        # HSTS only over TLS — sending it on plain HTTP is meaningless and
        # pinning a dev host to https is actively annoying.
        forwarded_proto = request.headers.get("x-forwarded-proto", "")
        secure = request.url.scheme == "https" or forwarded_proto == "https"
        if s.HSTS_ENABLED and secure:
            response.headers.setdefault(
                "Strict-Transport-Security",
                f"max-age={s.HSTS_MAX_AGE}; includeSubDomains; preload",
            )
        return response


class BodySizeLimitMiddleware:
    """Reject bodies over the configured ceiling (§35, §69).

    Written as raw ASGI rather than ``BaseHTTPMiddleware`` on purpose: only at
    this layer can the ``receive`` channel handed to the application be
    replaced, which is what makes the streaming byte count enforceable. A
    ``BaseHTTPMiddleware`` subclass cannot do it — ``call_next`` closes over the
    original channel, so a wrapper on ``request.receive`` is simply ignored.

    ``Content-Length`` is checked first (cheap, catches honest clients); since
    it is client-supplied, chunked and under-declared bodies are additionally
    counted as they arrive and cut off at the ceiling.
    """

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        s = get_settings()
        max_bytes = s.MAX_REQUEST_BYTES
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        if headers.get("content-type", "").startswith("application/json"):
            max_bytes = min(max_bytes, s.MAX_JSON_BYTES)

        declared = headers.get("content-length")
        if declared is not None:
            try:
                if int(declared) > max_bytes:
                    await _send_error(send, 413, f"request body exceeds {max_bytes} bytes")
                    return
            except ValueError:
                await _send_error(send, 400, "invalid content-length")
                return

        seen = 0
        exceeded = False

        async def counting_receive():
            nonlocal seen, exceeded
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > max_bytes:
                    exceeded = True
                    # Starve the application of further body instead of raising
                    # through it: it sees a truncated request and the response
                    # below is what actually reaches the client.
                    return {"type": "http.disconnect"}
            return message

        started = False
        original_send = send

        async def guarded_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await original_send(message)

        try:
            await self.app(scope, counting_receive, guarded_send)
        except Exception:
            if exceeded and not started:
                await _send_error(send, 413, f"request body exceeds {max_bytes} bytes")
                return
            raise
        if exceeded and not started:
            await _send_error(send, 413, f"request body exceeds {max_bytes} bytes")


async def _send_error(send, status: int, detail: str) -> None:
    body = json.dumps({"detail": detail}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"connection", b"close"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})
