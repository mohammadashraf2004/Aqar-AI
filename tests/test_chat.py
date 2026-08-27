from __future__ import annotations

import pytest

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def _seed(api, developer_ctx):
    ctx = developer_ctx
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"],
        json={"name": "Taj City", "city": "New Cairo", "area": "Fifth Settlement"},
    )
    pid = r.json()["id"]
    units = [
        ("TC-1", 3, "8200000", "160"),
        ("TC-2", 3, "9500000", "170"),
        ("TC-3", 2, "6000000", "120"),
        ("TC-4", 4, "15000000", "240"),
    ]
    for num, bd, price, area in units:
        rr = await api.post(
            f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
            headers=ctx["headers"],
            json={"unit_number": num, "property_type": "apartment", "area": area,
                  "bedrooms": bd, "price": price, "status": "available"},
        )
        assert rr.status_code == 201, rr.text
    return pid


async def _chat(api, message, session_id=None):
    r = await api.post("/api/v1/chat", json={"message": message, "session_id": session_id})
    assert r.status_code == 200, r.text
    return r.json()


async def test_property_search_turn(api, developer_ctx):
    await _seed(api, developer_ctx)
    res = await _chat(api, "عايز شقة 3 أوض في التجمع تحت 10 مليون")
    assert res["route"] == ["property"]
    assert res["preferences"]["bedrooms"] == 3
    assert res["preferences"]["budget"] == 10_000_000
    assert "New Cairo" in res["preferences"]["locations"]
    nums = {u["unit_number"] for u in res["property_result"]["search"]["units"]}
    assert {"TC-1", "TC-2"} <= nums
    assert "TC-4" not in nums  # over budget
    assert res["selected_units"]
    assert "match" in res["response"].lower() or "found" in res["response"].lower()


async def test_property_plus_investment_turn(api, developer_ctx):
    await _seed(api, developer_ctx)
    res = await _chat(api, "عايز شقة 3 أوض تحت 10 مليون وقولي هل أفضلهم استثمارياً")
    assert res["route"][:2] == ["property", "investment"]
    metrics = res["investment_result"]["metrics"]
    assert metrics and all("net_yield_pct" in m for m in metrics)
    assert "ESTIMATE" in res["investment_result"]["disclaimer"]


async def test_session_state_persists_and_viewing_creates_lead(api, developer_ctx):
    pid = await _seed(api, developer_ctx)
    _ = pid
    s = "sess_journey_1"
    r1 = await _chat(api, "معايا 2 مليون مقدم وعايز 3 أوض في التجمع تحت 10 مليون", s)
    assert r1["preferences"]["down_payment"] == 2_000_000

    # follow-up: preferences carried over; ask for a viewing
    r2 = await _chat(api, "التانية عجبتني، احجزلي معاينة", s)
    assert r2["preferences"]["bedrooms"] == 3  # carried from turn 1
    assert "lead" in r2["route"]
    assert r2["lead_result"]["lead"]["lead_id"]
    assert r2["lead_result"].get("viewing", {}).get("viewing_id")

    # the lead + viewing are persisted
    from sqlalchemy import select

    from models.db_schemes.lead import Lead, Viewing

    sm = api._sessionmaker
    async with sm() as db:
        leads = (await db.execute(select(Lead))).scalars().all()
        viewings = (await db.execute(select(Viewing))).scalars().all()
    assert len(leads) == 1
    assert len(viewings) == 1
    assert leads[0].lead_score > 0


async def test_knowledge_only_turn_without_kb_says_no_info(api, developer_ctx):
    await _seed(api, developer_ctx)
    res = await _chat(api, "ما هي سياسة الصيانة في المشروع؟")
    assert res["route"] == ["rag"]
    assert res["knowledge_result"]["has_support"] is False
    assert "don't have" in res["response"].lower() or "verified" in res["response"].lower()
