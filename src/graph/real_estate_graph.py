"""LangGraph orchestration (spec §15).

    START → extract → router → property → investment → rag → lead → respond → END

Agent nodes are linear (dependency order: property produces the units that
investment/lead analyse; rag scopes to the surfaced project) and each is a
no-op unless the router selected it — so multi-agent turns work without
forcing every agent to run.
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from agents.extract import extract_preferences
from agents.investment.agent import run as investment_run
from agents.lead.agent import run as lead_run
from agents.property.agent import run as property_run
from agents.rag.agent import run as rag_run
from agents.router.router import route as route_intents
from graph.respond import build_response
from graph.state import ConversationState, GraphDeps


def _deps(config) -> GraphDeps:
    return config["configurable"]["deps"]


async def _extract(state: ConversationState, config) -> dict:
    prefs = extract_preferences(state.get("message", ""), state.get("preferences", {}))
    return {"preferences": prefs}


async def _router(state: ConversationState, config) -> dict:
    return {"route": route_intents(state.get("message", ""), state.get("preferences", {}))}


def _guarded(name: str, fn):
    async def node(state: ConversationState, config) -> dict:
        if name not in state.get("route", []):
            return {}
        from core.observability import AGENT_RUNS

        AGENT_RUNS.labels(agent=name).inc()
        return await fn(state, _deps(config))

    node.__name__ = f"{name}_node"
    return node


async def _respond(state: ConversationState, config) -> dict:
    deps = _deps(config)
    return {"response": build_response(state, llm=deps.llm)}


def build_graph(checkpointer=None):
    g = StateGraph(ConversationState)
    g.add_node("extract", _extract)
    g.add_node("router", _router)
    g.add_node("property", _guarded("property", property_run))
    g.add_node("investment", _guarded("investment", investment_run))
    g.add_node("rag", _guarded("rag", rag_run))
    g.add_node("lead", _guarded("lead", lead_run))
    g.add_node("respond", _respond)

    g.add_edge(START, "extract")
    g.add_edge("extract", "router")
    g.add_edge("router", "property")
    g.add_edge("property", "investment")
    g.add_edge("investment", "rag")
    g.add_edge("rag", "lead")
    g.add_edge("lead", "respond")
    g.add_edge("respond", END)
    return g.compile(checkpointer=checkpointer)


_COMPILED = None


def get_graph():
    global _COMPILED
    if _COMPILED is None:
        _COMPILED = build_graph()
    return _COMPILED
