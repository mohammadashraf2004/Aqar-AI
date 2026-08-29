from __future__ import annotations

import pytest


@pytest.mark.unit
def test_observe_tool_counts_ok_and_error():
    from core.observability import TOOL_CALLS, observe_tool

    ok0 = TOOL_CALLS.labels(tool="unit_test_tool", status="ok")._value.get()
    err0 = TOOL_CALLS.labels(tool="unit_test_tool", status="error")._value.get()

    with observe_tool("unit_test_tool"):
        pass
    with pytest.raises(RuntimeError):
        with observe_tool("unit_test_tool"):
            raise RuntimeError("boom")

    assert TOOL_CALLS.labels(tool="unit_test_tool", status="ok")._value.get() == ok0 + 1
    assert TOOL_CALLS.labels(tool="unit_test_tool", status="error")._value.get() == err0 + 1


@pytest.mark.unit
def test_metric_families_registered():
    from prometheus_client import REGISTRY

    names = {m.name for m in REGISTRY.collect()}  # counters drop the _total suffix here
    for expected in {
        "tool_calls", "agent_runs", "chat_turns", "rag_retrievals",
        "recommendations", "leads_created", "viewings_requested", "voice_tokens_minted",
    }:
        assert expected in names, expected


@pytest.mark.unit
def test_langsmith_off_by_default(monkeypatch):
    from core.config import get_settings
    from core.observability import configure_langsmith

    monkeypatch.delenv("LANGCHAIN_TRACING_V2", raising=False)
    get_settings.cache_clear()
    configure_langsmith()  # LANGSMITH_TRACING=false -> no-op
    import os

    assert os.environ.get("LANGCHAIN_TRACING_V2") is None
    get_settings.cache_clear()


@pytest.mark.db
@pytest.mark.anyio
async def test_tool_call_path_increments_counter(api, developer_ctx, monkeypatch):
    from core.observability import TOOL_CALLS

    ctx = developer_ctx
    pr = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"], json={"name": "Metrics Proj", "city": "New Cairo"},
    )
    pid = pr.json()["id"]
    await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json={"unit_number": "M-1", "property_type": "apartment", "area": "150",
              "bedrooms": 3, "price": "8000000", "status": "available"},
    )

    before = TOOL_CALLS.labels(tool="search_units", status="ok")._value.get()

    # The voice bridge only serves sessions that were actually minted (§80).
    import services.voice.service as vs
    from voice.gemini_live import EphemeralToken

    monkeypatch.setattr(
        vs, "mint_ephemeral_token",
        lambda **kw: EphemeralToken(
            token="tok", expires_at="2099-01-01T00:00:00+00:00",
            model="m", session_id=kw["session_id"],
        ),
    )
    assert (
        await api.post(
            "/api/v1/voice/token", headers=ctx["headers"], json={"session_id": "m1"}
        )
    ).status_code == 200

    r = await api.post(
        "/api/v1/voice/tool-call",
        headers=ctx["headers"],
        json={"session_id": "m1", "name": "search_units", "args": {"bedrooms": 3}},
    )
    assert r.status_code == 200
    after = TOOL_CALLS.labels(tool="search_units", status="ok")._value.get()
    assert after == before + 1


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
