"""Domain metrics + LangSmith wiring (spec §43).

Never records API keys or ephemeral tokens.
"""
from __future__ import annotations

import os
import time
from contextlib import contextmanager

from prometheus_client import Counter, Histogram

from core.config import get_settings
from core.logging import get_logger

log = get_logger("observability")

# ── domain metrics ────────────────────────────────────────────────
TOOL_CALLS = Counter(
    "tool_calls_total", "Agent/voice tool calls", ["tool", "status"]
)
TOOL_LATENCY = Histogram(
    "tool_call_duration_seconds", "Tool call latency", ["tool"]
)
AGENT_RUNS = Counter("agent_runs_total", "LangGraph agent node runs", ["agent"])
CHAT_TURNS = Counter("chat_turns_total", "Chat turns processed", ["channel"])
RAG_RETRIEVALS = Counter(
    "rag_retrievals_total", "Knowledge retrievals", ["has_support"]
)
RECOMMENDATIONS = Counter("recommendations_total", "Recommendation runs")
LEADS_CREATED = Counter("leads_created_total", "Leads created or updated")
VIEWINGS_REQUESTED = Counter("viewings_requested_total", "Viewing requests")
VOICE_TOKENS = Counter("voice_tokens_minted_total", "Gemini Live ephemeral tokens minted")
INGEST_DOCS = Counter("documents_ingested_total", "Documents ingested", ["status"])


@contextmanager
def observe_tool(tool: str):
    start = time.perf_counter()
    status = "ok"
    try:
        yield
    except Exception:
        status = "error"
        raise
    finally:
        TOOL_LATENCY.labels(tool=tool).observe(time.perf_counter() - start)
        TOOL_CALLS.labels(tool=tool, status=status).inc()


# ── LangSmith ─────────────────────────────────────────────────────
def configure_langsmith() -> None:
    s = get_settings()
    if not (s.LANGSMITH_TRACING and s.LANGSMITH_API_KEY):
        return
    os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
    os.environ.setdefault("LANGCHAIN_API_KEY", s.LANGSMITH_API_KEY.get_secret_value())
    os.environ.setdefault("LANGCHAIN_PROJECT", s.LANGSMITH_PROJECT)
    log.info("observability.langsmith_enabled", project=s.LANGSMITH_PROJECT)
