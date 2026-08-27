"""Structured logging (structlog). JSON in prod, console-friendly locally.

Never log secrets or ephemeral tokens (report §43).
"""
from __future__ import annotations

import logging
import sys

import structlog

_configured = False

_SENSITIVE_KEYS = {
    "password",
    "password_hash",
    "token",
    "access_token",
    "refresh_token",
    "ephemeral_token",
    "authorization",
    "api_key",
    "jwt_secret",
    "secret",
    "gemini_api_key",
    "openai_api_key",
    "cohere_api_key",
}


def _redact(_logger, _method, event_dict):
    for key in list(event_dict.keys()):
        if key.lower() in _SENSITIVE_KEYS:
            event_dict[key] = "***"
    return event_dict


def configure_logging(settings=None) -> None:
    global _configured
    if _configured:
        return

    level_name = getattr(settings, "LOG_LEVEL", "INFO") if settings else "INFO"
    json_logs = getattr(settings, "LOG_JSON", True) if settings else True
    level = getattr(logging, level_name.upper(), logging.INFO)

    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=level)

    processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        _redact,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]
    processors.append(
        structlog.processors.JSONRenderer()
        if json_logs
        else structlog.dev.ConsoleRenderer()
    )

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    _configured = True


def get_logger(name: str | None = None):
    if not _configured:
        configure_logging()
    return structlog.get_logger(name)
