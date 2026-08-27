"""Single tool registry — used by the LangGraph agents and (Phase 9) by the
Gemini Live session. One definition, one implementation, both channels."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from tools import finance_tools, investment_tools, lead_tools, property_tools, rag_tools
from tools.context import ToolContext

ToolFn = Callable[..., Awaitable[dict]]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    fn: ToolFn
    description: str
    parameters: dict  # JSON-schema "properties" object
    required: tuple[str, ...] = ()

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
                 }),
        ToolSpec("request_viewing", lead_tools.request_viewing,
                 "Request a property viewing with the developer's sales team.",
                 {
                     "unit_id": {"type": _I},
                     "project_id": {"type": _I},
                     "preferred_slots": _ARR_S,
                     "contact_name": {"type": _S},
                     "contact_phone": {"type": _S},
                 }),
        ToolSpec("save_unit", lead_tools.save_unit,
                 "Save a unit to the signed-in user's shortlist.",
                 {"unit_id": {"type": _I}}, ("unit_id",)),
    ]
}


async def call_tool(name: str, ctx: ToolContext, **kwargs) -> dict:
    from core.observability import observe_tool

    spec = SPECS.get(name)
    if spec is None:
        return {"error": f"unknown tool {name!r}"}
    try:
        with observe_tool(name):
            return await spec.fn(ctx, **kwargs)
    except TypeError as exc:
        return {"error": f"bad arguments for {name}: {exc}"}


def gemini_declarations() -> list[dict]:
    """Function declarations for the Gemini Live session (Phase 9)."""
    return [
        {"name": s.name, "description": s.description, "parameters": s.json_schema()}
        for s in SPECS.values()
    ]
