from __future__ import annotations

import pytest

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def stub_minter(monkeypatch):
    """Replace the Gemini call so token minting works without an API key."""
    import services.voice.service as vs
    from voice.gemini_live import EphemeralToken

    monkeypatch.setattr(
        vs, "mint_ephemeral_token",
        lambda **kw: EphemeralToken(
            token="ephemeral-abc123", expires_at="2099-01-01T00:00:00+00:00",
            model="gemini-live-test", session_id=kw["session_id"],
        ),
    )


async def start_voice_session(api, ctx, session_id: str) -> None:
    """Mint a session the way a real client does.

    ``/voice/tool-call`` deliberately refuses a session id that was never
    minted for the caller, so tests have to go through the front door (§80).
    """
    r = await api.post(
        "/api/v1/voice/token",
        headers=ctx["headers"],
        json={"session_id": session_id, "language": "ar"},
    )
    assert r.status_code == 200, r.text


# ── pure / unit ───────────────────────────────────────────────
@pytest.mark.unit
def test_tool_declarations_shape():
    """Declarations are scoped to what the principal may actually call (§24)."""
    from core.enums import UserRole
    from tools.context import Principal
    from tools.registry import SPECS, gemini_declarations

    signed_in = gemini_declarations(Principal(user_id=1, role=UserRole.USER))
    assert {d["name"] for d in signed_in} == set(SPECS)
    for d in signed_in:
        assert d["description"]
        assert d["parameters"]["type"] == "object"
        assert isinstance(d["parameters"]["properties"], dict)

    # An anonymous session is never told about the tools that write data.
    anonymous = {d["name"] for d in gemini_declarations()}
    assert "search_units" in anonymous
    assert {"create_lead", "request_viewing", "save_unit"}.isdisjoint(anonymous)


@pytest.mark.unit
def test_voice_system_prompt_bilingual():
    from services.voice.service import GeminiLiveService

    svc = GeminiLiveService(session=None)
    en = svc.system_instruction("en")
    ar = svc.system_instruction("ar")
    assert "never invent" in en.lower()
    assert "لا" in ar or "ما" in ar  # Arabic negation — the "don't invent" rules
    assert "estimate" in en.lower()


# ── HTTP ──────────────────────────────────────────────────────
async def test_config_never_leaks_key(api):
    r = await api.get("/api/v1/voice/config")
    assert r.status_code == 200
    body = r.json()
    assert "model" in body and "input_sample_rate" in body
    assert "key" not in " ".join(str(v).lower() for v in body.values())
    assert "GEMINI_API_KEY" not in r.text


async def test_token_requires_auth(api):
    r = await api.post("/api/v1/voice/token", json={"language": "ar"})
    assert r.status_code == 401


async def test_token_503_without_key(api, developer_ctx, monkeypatch):
    """No key configured → refuse, and never fall back to shipping one.

    The absence of a key is forced here rather than assumed. This test used to
    rely on the developer's environment not having one — and on google-genai
    being too old to mint at all — so once the SDK was upgraded to a version
    that supports ephemeral tokens it started passing a *real* mint request to
    Google and getting 200 back. A test that only holds while a dependency is
    broken is not testing anything.
    """
    import voice.gemini_live as gl
    from voice.gemini_live import VoiceUnavailableError

    def no_key(**_kw):
        raise VoiceUnavailableError("GEMINI_API_KEY is not configured")

    monkeypatch.setattr(gl, "mint_ephemeral_token", no_key)
    import services.voice.service as vs

    monkeypatch.setattr(vs, "mint_ephemeral_token", no_key)

    r = await api.post(
        "/api/v1/voice/token", headers=developer_ctx["headers"], json={"language": "en"}
    )
    assert r.status_code in (501, 503)
    assert "key" in r.text.lower() or "token" in r.text.lower()


async def test_token_success_with_stubbed_minter(api, developer_ctx, stub_minter):
    r = await api.post(
        "/api/v1/voice/token",
        headers=developer_ctx["headers"],
        json={"session_id": "sess_voice_1", "language": "ar"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["token"] == "ephemeral-abc123"
    assert body["session_id"] == "sess_voice_1"
    assert body["config"]["tools"][0]["function_declarations"]
    assert "system_instruction" in body["config"]
    # the permanent key must never appear
    assert "sk-" not in r.text and "AIza" not in r.text


async def test_tool_call_shares_the_text_tool_layer(api, developer_ctx, stub_minter):
    ctx = developer_ctx
    pr = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"], json={"name": "Voice Proj", "city": "New Cairo"},
    )
    pid = pr.json()["id"]
    await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json={"unit_number": "V-1", "property_type": "apartment", "area": "150",
              "bedrooms": 3, "price": "8000000", "status": "available"},
    )

    await start_voice_session(api, ctx, "sv1")
    r = await api.post(
        "/api/v1/voice/tool-call",
        headers=ctx["headers"],
        json={"session_id": "sv1", "name": "search_units", "args": {"bedrooms": 3, "city": "New Cairo"}},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["name"] == "search_units"
    assert body["result"]["total"] >= 1
    assert body["result"]["units"][0]["unit_number"] == "V-1"


async def test_tool_call_create_lead_persists(api, developer_ctx, stub_minter):
    ctx = developer_ctx
    await start_voice_session(api, ctx, "sv2")
    # authed user so the lead attaches to a user
    r = await api.post(
        "/api/v1/voice/tool-call",
        headers=ctx["headers"],
        json={
            "session_id": "sv2",
            "name": "create_lead",
            "args": {"preferences": {"budget": 9000000, "bedrooms": 3, "locations": ["New Cairo"]},
                     "buying_timeline": "3 months"},
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["result"]["lead_id"]

    from sqlalchemy import select

    from models.db_schemes.lead import Lead

    async with api._sessionmaker() as s:
        leads = (await s.execute(select(Lead))).scalars().all()
    assert len(leads) == 1 and leads[0].lead_score > 0


async def test_transcript_and_resumption_persist(api, developer_ctx):
    headers = developer_ctx["headers"]
    r = await api.post(
        "/api/v1/voice/transcript",
        headers=headers,
        json={"session_id": "sv3", "role": "user", "text": "عايز شقة في التجمع"},
    )
    assert r.status_code == 204
    await api.post(
        "/api/v1/voice/transcript",
        headers=headers,
        json={"session_id": "sv3", "role": "assistant", "text": "تمام، ميزانيتك كام؟"},
    )
    r = await api.post(
        "/api/v1/voice/resumption",
        headers=headers,
        json={"session_id": "sv3", "handle": "resume-token-xyz"},
    )
    assert r.status_code == 204

    from sqlalchemy import select

    from models.db_schemes.conversation import Conversation

    async with api._sessionmaker() as s:
        conv = (
            await s.execute(select(Conversation).where(Conversation.session_id == "sv3"))
        ).scalar_one()
    assert len(conv.transcript) == 2
    assert conv.transcript[0]["text"].startswith("عايز")
    assert conv.voice_resumption_handle == "resume-token-xyz"
    assert conv.channel.value == "voice"


async def test_voice_and_text_share_conversation_state(api, developer_ctx, stub_minter):
    ctx = developer_ctx
    pr = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"], json={"name": "Shared State Proj", "city": "New Cairo"},
    )
    pid = pr.json()["id"]
    await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json={"unit_number": "S-1", "property_type": "apartment", "area": "150",
              "bedrooms": 3, "price": "8000000", "status": "available"},
    )
    # text turn sets preferences on session "shared1"
    await api.post(
        "/api/v1/chat",
        headers=ctx["headers"],
        json={"session_id": "shared1", "message": "عايز 3 أوض في التجمع تحت 10 مليون"},
    )
    await start_voice_session(api, ctx, "shared1")
    # voice tool-call on the same session reads them for recommendations
    r = await api.post(
        "/api/v1/voice/tool-call",
        headers=ctx["headers"],
        json={"session_id": "shared1", "name": "recommend_units",
              "args": {"preferences": {"bedrooms": 3, "locations": ["New Cairo"]}}},
    )
    assert r.status_code == 200, r.text
    assert r.json()["result"]["recommendations"]
