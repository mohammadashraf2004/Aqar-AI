"""Audit trail + security event logging (security spec §56–58).

Two distinct channels, deliberately kept apart:

* :func:`log_security_event` — structured application log. Cheap, fire-and-forget,
  used for high-volume signals (401/403/429, throttling, guardrail hits) that
  feed monitoring and alerting but do not belong in a durable ledger.
* :func:`record` — a row in ``audit_logs``. Reserved for actions a human may
  later have to account for: authentication outcomes, permission changes,
  inventory and document mutations, lead access, admin actions.

Audit rows are written on their **own** session, committed independently of the
request transaction. A request that fails and rolls back must still leave its
audit trail behind — that is the whole point of the ledger.

Never pass credentials, tokens, password hashes, raw authorization headers or
whole request bodies into ``meta``. The logging pipeline redacts known key
names (``core.logging._redact``) but the audit table has no such net.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from core.config import get_settings
from core.enums import AuditResult, UserRole
from core.logging import get_logger

if TYPE_CHECKING:  # pragma: no cover
    from fastapi import Request

log = get_logger("security")

# Action names are stable strings — dashboards and alerts key on them (§57).
AUTH_LOGIN_SUCCESS = "AUTH_LOGIN_SUCCESS"
AUTH_LOGIN_FAILURE = "AUTH_LOGIN_FAILURE"
AUTH_REGISTERED = "AUTH_REGISTERED"
AUTH_LOGOUT = "AUTH_LOGOUT"
AUTH_TOKEN_REFRESHED = "AUTH_TOKEN_REFRESHED"
AUTH_TOKEN_REJECTED = "AUTH_TOKEN_REJECTED"
AUTH_PASSWORD_RESET_REQUESTED = "AUTH_PASSWORD_RESET_REQUESTED"
AUTH_PASSWORD_CHANGED = "AUTH_PASSWORD_CHANGED"
AUTH_MFA_ENABLED = "AUTH_MFA_ENABLED"
AUTH_MFA_DISABLED = "AUTH_MFA_DISABLED"
AUTH_MFA_FAILED = "AUTH_MFA_FAILED"

PERMISSION_DENIED = "PERMISSION_DENIED"

ADMIN_CREATED_DEVELOPER = "ADMIN_CREATED_DEVELOPER"
ADMIN_CHANGED_PERMISSION = "ADMIN_CHANGED_PERMISSION"

DEVELOPER_INVITED_MEMBER = "DEVELOPER_INVITED_MEMBER"
DEVELOPER_REVOKED_INVITE = "DEVELOPER_REVOKED_INVITE"
DEVELOPER_REISSUED_INVITE = "DEVELOPER_REISSUED_INVITE"
DEVELOPER_ACCEPTED_INVITE = "DEVELOPER_ACCEPTED_INVITE"
DEVELOPER_CHANGED_MEMBER_ROLE = "DEVELOPER_CHANGED_MEMBER_ROLE"
DEVELOPER_REMOVED_MEMBER = "DEVELOPER_REMOVED_MEMBER"

DEVELOPER_CREATED_PROJECT = "DEVELOPER_CREATED_PROJECT"
DEVELOPER_UPDATED_PROJECT = "DEVELOPER_UPDATED_PROJECT"
DEVELOPER_CREATED_UNIT = "DEVELOPER_CREATED_UNIT"
DEVELOPER_UPDATED_UNIT = "DEVELOPER_UPDATED_UNIT"
DEVELOPER_DELETED_UNIT = "DEVELOPER_DELETED_UNIT"
DEVELOPER_IMPORTED_INVENTORY = "DEVELOPER_IMPORTED_INVENTORY"
DEVELOPER_UPLOADED_DOCUMENT = "DEVELOPER_UPLOADED_DOCUMENT"
DEVELOPER_DELETED_DOCUMENT = "DEVELOPER_DELETED_DOCUMENT"
DEVELOPER_UPLOADED_3D = "DEVELOPER_UPLOADED_3D"
DEVELOPER_DELETED_3D = "DEVELOPER_DELETED_3D"
DEVELOPER_UPLOADED_IMAGE = "DEVELOPER_UPLOADED_IMAGE"
DEVELOPER_DELETED_IMAGE = "DEVELOPER_DELETED_IMAGE"
DEVELOPER_ACCESSED_LEAD = "DEVELOPER_ACCESSED_LEAD"
DEVELOPER_UPDATED_LEAD = "DEVELOPER_UPDATED_LEAD"

USER_REQUESTED_VIEWING = "USER_REQUESTED_VIEWING"
USER_CREATED_LEAD = "USER_CREATED_LEAD"

VOICE_SESSION_STARTED = "VOICE_SESSION_STARTED"
VOICE_SESSION_ENDED = "VOICE_SESSION_ENDED"
VOICE_SESSION_DENIED = "VOICE_SESSION_DENIED"

AI_TOOL_DENIED = "AI_TOOL_DENIED"
AI_GUARDRAIL_TRIGGERED = "AI_GUARDRAIL_TRIGGERED"


def log_security_event(event: str, **fields: Any) -> None:
    """Structured security log line. Never raises — logging must not break a request."""
    try:
        log.info(event, **fields)
    except Exception:  # noqa: BLE001  # pragma: no cover
        pass


class RequestFacts:
    """The request-scoped fields every audit row carries (§57)."""

    __slots__ = ("ip", "user_agent", "request_id")

    def __init__(
        self, ip: str | None = None, user_agent: str | None = None, request_id: str | None = None
    ) -> None:
        self.ip = ip
        self.user_agent = (user_agent or None) and user_agent[:256]
        self.request_id = request_id

    @classmethod
    def from_request(cls, request: Request | None) -> RequestFacts:
        if request is None:
            return cls()
        from core.ratelimit import client_ip

        return cls(
            ip=client_ip(request),
            user_agent=request.headers.get("user-agent"),
            request_id=getattr(request.state, "request_id", None),
        )


async def record(
    action: str,
    *,
    actor_id: int | None = None,
    actor_role: UserRole | None = None,
    developer_id: int | None = None,
    resource_type: str | None = None,
    resource_id: str | int | None = None,
    result: AuditResult = AuditResult.SUCCESS,
    request: Request | None = None,
    facts: RequestFacts | None = None,
    **meta: Any,
) -> None:
    """Append one row to ``audit_logs``.

    Best-effort by design: an audit write failing must not turn a successful
    business operation into a 500. Failures are logged loudly instead, which is
    what monitoring alerts on (§58).
    """
    s = get_settings()
    facts = facts or RequestFacts.from_request(request)
    log_security_event(
        action,
        actor_id=actor_id,
        developer_id=developer_id,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        result=result.value,
        ip=facts.ip,
        request_id=facts.request_id,
        **meta,
    )
    if not s.AUDIT_ENABLED:
        return

    try:
        from database.session import get_sessionmaker
        from models.db_schemes.audit import AuditLog

        async with get_sessionmaker()() as session:
            session.add(
                AuditLog(
                    actor_id=actor_id,
                    actor_role=actor_role,
                    developer_id=developer_id,
                    action=action[:64],
                    resource_type=resource_type[:48] if resource_type else None,
                    resource_id=str(resource_id)[:64] if resource_id is not None else None,
                    result=result,
                    ip=facts.ip,
                    user_agent=facts.user_agent,
                    request_id=facts.request_id,
                    meta={k: v for k, v in meta.items() if v is not None},
                )
            )
            await session.commit()
    except Exception as exc:  # noqa: BLE001
        log.warning("audit.write_failed", action=action, error=str(exc))


def actor_fields(user: Any) -> dict[str, Any]:
    """Extract ``actor_id`` / ``actor_role`` from a ``User`` (or nothing if anonymous)."""
    if user is None:
        return {}
    return {"actor_id": getattr(user, "id", None), "actor_role": getattr(user, "role", None)}
