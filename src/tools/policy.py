"""Tool authorization and argument validation (security spec §24–25).

Every tool declares the access level it requires. ``call_tool`` checks that
level against the authenticated :class:`~tools.context.Principal` *before*
dispatching — the model's own judgement never enters into it.

Arguments are treated exactly like a request body from an untrusted client:
unknown keys rejected, types coerced or refused, required keys enforced, and
numeric ranges clamped to the same ceilings the HTTP schemas use. A model that
asks for ``limit=100000`` gets the same answer a curl user would.
"""
from __future__ import annotations

from typing import Any

from core.enums import StrEnum
from tools.context import Principal


class ToolAccess(StrEnum):
    PUBLIC = "public"                    # anonymous callers included
    AUTHENTICATED = "authenticated"      # any signed-in user
    DEVELOPER = "developer"              # a member of some developer
    DEVELOPER_ADMIN = "developer_admin"  # admin of some developer
    PLATFORM_ADMIN = "platform_admin"


class ToolAuthorizationError(Exception):
    def __init__(self, tool: str, required: ToolAccess) -> None:
        super().__init__(f"tool {tool!r} requires {required.value} access")
        self.tool = tool
        self.required = required


class ToolArgumentError(Exception):
    pass


def authorize(tool: str, required: ToolAccess, principal: Principal) -> None:
    """Raise :class:`ToolAuthorizationError` unless ``principal`` clears ``required``."""
    ok = {
        ToolAccess.PUBLIC: True,
        ToolAccess.AUTHENTICATED: principal.is_authenticated,
        ToolAccess.DEVELOPER: principal.is_developer,
        ToolAccess.DEVELOPER_ADMIN: principal.is_developer_admin,
        ToolAccess.PLATFORM_ADMIN: principal.is_platform_admin,
    }[required]
    if not ok:
        raise ToolAuthorizationError(tool, required)


# Ceilings mirrored from the HTTP schemas so both entry points behave alike.
_NUMERIC_CLAMPS: dict[str, tuple[float, float]] = {
    "limit": (1, 100),
    "top_k": (1, 20),
    "latitude": (-90, 90),
    "longitude": (-180, 180),
    "radius_km": (0.1, 500),
    "bedrooms": (0, 20),
    "bedrooms_min": (0, 20),
    "bedrooms_max": (0, 20),
    "installment_months": (1, 480),
    "down_payment_percentage": (0, 100),
    "maintenance_percentage": (0, 100),
    "balloon_percentage": (0, 100),
}

_MAX_STRING = 500
_MAX_ARRAY = 50
_MAX_OBJECT_KEYS = 40


def _coerce(name: str, value: Any, schema: dict) -> Any:
    kind = schema.get("type")

    if kind == "integer":
        if isinstance(value, bool):
            raise ToolArgumentError(f"{name!r} must be an integer")
        try:
            value = int(value)
        except (TypeError, ValueError):
            raise ToolArgumentError(f"{name!r} must be an integer") from None
    elif kind == "number":
        if isinstance(value, bool):
            raise ToolArgumentError(f"{name!r} must be a number")
        try:
            value = float(value)
        except (TypeError, ValueError):
            raise ToolArgumentError(f"{name!r} must be a number") from None
    elif kind == "boolean":
        if not isinstance(value, bool):
            raise ToolArgumentError(f"{name!r} must be a boolean")
    elif kind == "string":
        if not isinstance(value, str):
            raise ToolArgumentError(f"{name!r} must be a string")
        value = value[:_MAX_STRING]
    elif kind == "array":
        if not isinstance(value, list):
            raise ToolArgumentError(f"{name!r} must be an array")
        if len(value) > _MAX_ARRAY:
            raise ToolArgumentError(f"{name!r} may contain at most {_MAX_ARRAY} items")
        item_schema = schema.get("items") or {}
        value = [_coerce(f"{name}[]", v, item_schema) for v in value]
    elif kind == "object":
        if not isinstance(value, dict):
            raise ToolArgumentError(f"{name!r} must be an object")
        if len(value) > _MAX_OBJECT_KEYS:
            raise ToolArgumentError(f"{name!r} has too many keys")

    if kind in ("integer", "number") and name in _NUMERIC_CLAMPS:
        low, high = _NUMERIC_CLAMPS[name]
        value = type(value)(min(max(value, low), high))
    return value


def validate_arguments(tool: str, spec_parameters: dict, required: tuple[str, ...], args: dict) -> dict:
    """Validate model-supplied arguments against the tool's declared schema.

    Unknown keys are an error rather than a silent drop: a model inventing
    ``developer_id`` or ``visibility`` is a signal worth surfacing, not
    something to quietly ignore (§25).
    """
    if not isinstance(args, dict):
        raise ToolArgumentError("arguments must be an object")

    unknown = set(args) - set(spec_parameters)
    if unknown:
        raise ToolArgumentError(f"unknown argument(s) for {tool}: {sorted(unknown)}")

    missing = [k for k in required if args.get(k) is None]
    if missing:
        raise ToolArgumentError(f"missing required argument(s) for {tool}: {missing}")

    out: dict[str, Any] = {}
    for key, value in args.items():
        if value is None:
            continue
        out[key] = _coerce(key, value, spec_parameters[key] or {})
    return out
