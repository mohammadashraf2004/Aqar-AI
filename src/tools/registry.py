"""Single tool registry — used by the LangGraph agents and (Phase 9) by the
Gemini Live session. One definition, one implementation, both channels."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from tools import finance_tools, investment_tools, lead_tools, property_tools, rag_tools
from tools.context import ToolBudgetExceededError, ToolContext
from tools.policy import (
    ToolAccess,
    ToolArgumentError,
    ToolAuthorizationError,
    authorize,
    validate_arguments,
)

ToolFn = Callable[..., Awaitable[dict]]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    fn: ToolFn
    description: str
    parameters: dict  # JSON-schema "properties" object
    required: tuple[str, ...] = ()
    # Minimum principal required to invoke this tool (security spec §24).
    # Enforced by ``call_tool``, never by the model.
    access: ToolAccess = ToolAccess.PUBLIC

    def json_schema(self) -> dict:
        return {
            "type": "object",
            "properties": self.parameters,
            "required": list(self.required),
        }


_S = "string"
_I = "integer"
_N = "number"
_B = "boolean"
_ARR_I = {"type": "array", "items": {"type": "integer"}}
_ARR_S = {"type": "array", "items": {"type": "string"}}

_SEARCH_PARAMS = {
    "query": {"type": _S, "description": "free-text keywords (Arabic or English)"},
    "city": {"type": _S},
    "area": {"type": _S},
    "bedrooms": {"type": _I},
    "bedrooms_min": {"type": _I},
    "min_price": {"type": _N, "description": "EGP"},
    "max_price": {"type": _N, "description": "EGP"},
    "min_area": {"type": _N, "description": "m²"},
    "property_type": {"type": "array", "items": {"type": _S}},
    "has_3d": {"type": _B},
    "latitude": {"type": _N},
    "longitude": {"type": _N},
    "radius_km": {"type": _N},
    "sort": {"type": _S},
    "limit": {"type": _I},
}

SPECS: dict[str, ToolSpec] = {
    s.name: s
    for s in [
        ToolSpec("search_units", property_tools.search_units,
                 "Search real developer inventory with structured filters + location + keywords.",
                 _SEARCH_PARAMS),
        ToolSpec("get_available_units", property_tools.get_available_units,
                 "Like search_units but restricted to currently-available units.", _SEARCH_PARAMS),
        ToolSpec("get_unit_details", property_tools.get_unit_details,
                 "Full detail for one unit incl. payment plans and 3D availability.",
                 {"unit_id": {"type": _I}}, ("unit_id",)),
        ToolSpec("get_project_details", property_tools.get_project_details,
                 "Project detail incl. phases, amenities, delivery.",
                 {"project_id": {"type": _I}}, ("project_id",)),
        ToolSpec("get_developer_details", property_tools.get_developer_details,
                 "Developer profile and reputation.",
                 {"developer_id": {"type": _I}}, ("developer_id",)),
        ToolSpec("compare_units", property_tools.compare_units,
                 "Side-by-side comparison of 2+ units.",
                 {"unit_ids": _ARR_I}, ("unit_ids",)),
        ToolSpec("compare_projects", property_tools.compare_projects,
                 "Side-by-side comparison of 2+ projects.",
                 {"project_ids": _ARR_I}, ("project_ids",)),
        ToolSpec("recommend_units", property_tools.recommend_units,
                 "Rank units for a user's preference profile (deterministic scoring).",
                 {"preferences": {"type": "object"}, "unit_ids": _ARR_I, "limit": {"type": _I}},
                 ("preferences",)),
        ToolSpec("calculate_payment_plan", finance_tools.calculate_payment_plan,
                 "Deterministic instalment schedule for a price + down payment + term.",
                 {
                     "total_price": {"type": _N, "description": "EGP"},
                     "down_payment_percentage": {"type": _N},
                     "down_payment": {"type": _N, "description": "EGP"},
                     "installment_months": {"type": _I},
                     "frequency": {"type": _S},
                     "maintenance_percentage": {"type": _N},
                     "balloon_percentage": {"type": _N},
                 }, ("total_price", "installment_months")),
        ToolSpec("calculate_affordability", finance_tools.calculate_affordability,
                 "Max affordable unit price from monthly budget + available down payment.",
                 {
                     "monthly_budget": {"type": _N, "description": "EGP/month"},
                     "down_payment_available": {"type": _N, "description": "EGP"},
                     "installment_months": {"type": _I},
                     "frequency": {"type": _S},
                 }, ("monthly_budget", "down_payment_available", "installment_months")),
        ToolSpec("calculate_investment_metrics", investment_tools.calculate_investment_metrics,
                 "ESTIMATE-based rental yield, ROI and price/m² comparables for a unit.",
                 {"unit_id": {"type": _I}}, ("unit_id",)),
        ToolSpec("compare_investment_options", investment_tools.compare_investment_options,
                 "Rank units by estimated investment return.",
                 {"unit_ids": _ARR_I}, ("unit_ids",)),
        ToolSpec("get_market_comparables", investment_tools.get_market_comparables,
                 "Price/m² of comparable available units (from the database).",
                 {"unit_id": {"type": _I}}, ("unit_id",)),
        ToolSpec("search_project_knowledge", rag_tools.search_project_knowledge,
                 "Retrieve grounded context about a project/developer (brochures, FAQs, policies). "
                 "Returns has_support=false when nothing relevant is found.",
                 {"query": {"type": _S}, "filters": {"type": "object"}, "top_k": {"type": _I}},
                 ("query",)),
        ToolSpec("create_lead", lead_tools.create_lead,
                 "Create/update a qualified lead from the user's preferences and selections.",
                 {
                     "preferences": {"type": "object"},
                     "selected_units": _ARR_I,
                     "selected_projects": _ARR_I,
                     "buying_timeline": {"type": _S},
                 },
                 access=ToolAccess.AUTHENTICATED),
        ToolSpec("request_viewing", lead_tools.request_viewing,
                 "Request a property viewing with the developer's sales team.",
                 {
                     "unit_id": {"type": _I},
                     "project_id": {"type": _I},
                     "preferred_slots": _ARR_S,
                     "contact_name": {"type": _S},
                     "contact_phone": {"type": _S},
                 },
                 access=ToolAccess.AUTHENTICATED),
        ToolSpec("save_unit", lead_tools.save_unit,
                 "Save a unit to the signed-in user's shortlist.",
                 {"unit_id": {"type": _I}}, ("unit_id",),
                 access=ToolAccess.AUTHENTICATED),
    ]
}


async def call_tool(name: str, ctx: ToolContext, **kwargs) -> dict:
    """Dispatch a tool call from an agent or from Gemini Live.

    The order matters and is the whole security story of §24–25:

    1. **Budget** — a turn gets a fixed number of tool calls (§22–23), so a
       looping agent stops on its own rather than on a timeout.
    2. **Authorization** — checked against the authenticated principal on the
       context. An unknown tool name is refused the same way, so probing the
       registry tells a caller nothing.
    3. **Argument validation** — model-chosen arguments are validated and
       clamped exactly like an untrusted request body.

    Only then does the implementation run — and it still performs its own
    ownership checks, because defence in depth is the point (§112).
    """
    from core.audit import AI_TOOL_DENIED, log_security_event
    from core.observability import observe_tool

    spec = SPECS.get(name)
    if spec is None:
        log_security_event(AI_TOOL_DENIED, tool=name, reason="unknown_tool")
        return {"error": f"unknown tool {name!r}"}

    try:
        ctx.consume_call()
    except ToolBudgetExceededError as exc:
        log_security_event(AI_TOOL_DENIED, tool=name, reason="budget_exhausted")
        return {"error": str(exc)}

    try:
        authorize(name, spec.access, ctx.principal)
    except ToolAuthorizationError as exc:
        log_security_event(
            AI_TOOL_DENIED,
            tool=name,
            reason="unauthorized",
            required=spec.access.value,
            user_id=ctx.principal.user_id,
        )
        return {"error": str(exc)}

    try:
        args = validate_arguments(name, spec.parameters, spec.required, kwargs)
    except ToolArgumentError as exc:
        log_security_event(AI_TOOL_DENIED, tool=name, reason="bad_arguments")
        return {"error": str(exc)}

    try:
        with observe_tool(name):
            return await spec.fn(ctx, **args)
    except TypeError as exc:
        return {"error": f"bad arguments for {name}: {exc}"}


def gemini_declarations(principal=None) -> list[dict]:
    """Function declarations for the Gemini Live session.

    Filtered by what ``principal`` is allowed to call, so the model is never
    told about a tool it would only be refused for (§24, §31). Withholding the
    declaration is a usability measure, not the control — ``call_tool``
    re-checks every invocation.
    """
    from tools.context import Principal

    principal = principal or Principal.anonymous()
    out = []
    for spec in SPECS.values():
        try:
            authorize(spec.name, spec.access, principal)
        except ToolAuthorizationError:
            continue
        out.append(
            {"name": spec.name, "description": spec.description, "parameters": spec.json_schema()}
        )
    return out
