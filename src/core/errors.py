"""Error sanitisation (security spec §59–60).

A production error response says what went wrong at the level the caller needs
and nothing more. Stack traces, SQL, filesystem paths, environment values,
driver messages and internal service names go to the structured log — where
they are useful — and never into the response body.

Every response carries the request id so an operator can join a user's report
to the full internal detail (§107).

Outside production the original detail is preserved, because hiding it there
just makes debugging harder without protecting anything.
"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from core.config import get_settings
from core.logging import get_logger

log = get_logger("errors")

_GENERIC = "internal server error"


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _payload(detail, request: Request) -> dict:
    body: dict = {"detail": detail}
    rid = _request_id(request)
    if rid:
        body["request_id"] = rid
    return body


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """HTTPExceptions are raised deliberately, so their detail is already
    caller-safe — pass it through, but never leak a 5xx detail in production."""
    detail = exc.detail
    if exc.status_code >= 500 and get_settings().is_prod:
        log.error("http.server_error", status=exc.status_code, detail=str(detail))
        detail = _GENERIC
    return JSONResponse(
        _payload(detail, request),
        status_code=exc.status_code,
        headers=getattr(exc, "headers", None),
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """422s echo the offending field names but not the submitted values — a
    validation error on a password field must not print the password back."""
    errors = [
        {"loc": [str(p) for p in e.get("loc", [])], "msg": e.get("msg"), "type": e.get("type")}
        for e in exc.errors()
    ]
    return JSONResponse(
        _payload(errors, request), status_code=status.HTTP_422_UNPROCESSABLE_ENTITY
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Last line of defence. The traceback goes to the log; the caller gets a
    generic message plus the request id."""
    log.exception(
        "http.unhandled_exception",
        path=request.url.path,
        method=request.method,
        error_type=type(exc).__name__,
    )
    detail = _GENERIC if get_settings().is_prod else f"{type(exc).__name__}: {exc}"
    return JSONResponse(
        _payload(detail, request), status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
    )


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
