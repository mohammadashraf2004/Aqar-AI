"""Request-scoped structured logging and correlation id (security spec §107).

Binds a request id + method + path to structlog contextvars, exposes the id on
``request.state`` for the audit layer, echoes it back as ``X-Request-ID``, and
logs completion with latency + status. Authorization failures and throttling
are additionally emitted as security events for monitoring (§58, §108).

Never logs auth headers, tokens or bodies. The request id is a correlation
handle only — it is never accepted as proof of anything (§107).
"""
from __future__ import annotations

import re
import time
import uuid

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from core.logging import get_logger

log = get_logger("http")

# Client-supplied ids are echoed, so constrain them: an unbounded header would
# otherwise land in logs and the audit table verbatim.
_SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

_SECURITY_STATUSES = {401: "auth.unauthorized", 403: "auth.forbidden", 429: "ratelimit.blocked"}


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        supplied = request.headers.get("x-request-id", "")
        request_id = supplied if _SAFE_REQUEST_ID.match(supplied) else uuid.uuid4().hex[:16]
        request.state.request_id = request_id

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id, method=request.method, path=request.url.path
        )
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 1)
            log.info("http.request", status=status, duration_ms=duration_ms)
            event = _SECURITY_STATUSES.get(status)
            if event is not None:
                from core.ratelimit import client_ip

                log.warning(
                    event,
                    status=status,
                    path=request.url.path,
                    method=request.method,
                    ip=client_ip(request),
                )
            structlog.contextvars.clear_contextvars()
