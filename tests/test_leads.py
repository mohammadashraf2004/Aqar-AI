from __future__ import annotations

import pytest
from tests.conftest import bootstrap_developer_ctx

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def _project_with_unit(api, ctx):
    pr = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"], json={"name": "Leads Proj", "city": "New Cairo"},
    )
    pid = pr.json()["id"]
    ur = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json={"unit_number": "L-1", "property_type": "apartment", "area": "150",
              "bedrooms": 3, "price": "8000000", "status": "available"},
    )
    return pid, ur.json()["id"]


async def test_create_lead_scores_from_preferences(api):
    r = await api.post(
        "/api/v1/leads",
        json={"preferences": {"budget": 9_000_000, "down_payment": 2_000_000,
                              "bedrooms": 3, "locations": ["New Cairo"]},
              "buying_timeline": "this month"},
    )
    assert r.status_code == 201, r.text
    lead = r.json()
    assert lead["lead_score"] > 40
    assert lead["status"] in ("new", "qualified")

    # a bare lead scores much lower
    r2 = await api.post("/api/v1/leads", json={"preferences": {}})
    assert r2.json()["lead_score"] < lead["lead_score"]


async def test_lead_attaches_to_user_and_me_leads(api, developer_ctx):
    r = await api.post(
        "/api/v1/leads",
        headers=developer_ctx["headers"],
        json={"preferences": {"bedrooms": 2, "locations": ["Sheikh Zayed"]}},
    )
    assert r.status_code == 201
    lead_id = r.json()["id"]
    r = await api.get("/api/v1/me/leads", headers=developer_ctx["headers"])
    assert [x["id"] for x in r.json()] == [lead_id]


async def test_viewing_routes_to_developer_and_shows_in_inbox(api, developer_ctx):
    ctx = developer_ctx
    _pid, uid = await _project_with_unit(api, ctx)

    # user creates a lead then requests a viewing
    await api.post("/api/v1/leads", headers=ctx["headers"],
                   json={"preferences": {"bedrooms": 3, "budget": 9_000_000}})
    r = await api.post(
        "/api/v1/viewings",
        headers=ctx["headers"],
        json={"unit_id": uid, "preferred_slots": ["2026-09-01T10:00"],
              "contact_name": "Sara", "contact_phone": "+201000000000"},
    )
    assert r.status_code == 201, r.text
    v = r.json()
    assert v["unit_id"] == uid
    assert v["status"] == "requested"

    # developer inbox
    r = await api.get(
        f"/api/v1/developer/{ctx['developer_id']}/leads", headers=ctx["headers"]
    )
    leads = r.json()
    assert len(leads) == 1
    assert leads[0]["developer_id"] == ctx["developer_id"]
    assert leads[0]["status"] == "viewing_scheduled"
    assert leads[0]["lead_score"] >= 40

    r = await api.get(
        f"/api/v1/developer/{ctx['developer_id']}/viewings", headers=ctx["headers"]
    )
    assert len(r.json()) == 1 and r.json()[0]["contact_name"] == "Sara"


async def test_lead_inbox_is_developer_scoped(api, developer_ctx):
    ctx = developer_ctx
    _pid, uid = await _project_with_unit(api, ctx)
    await api.post("/api/v1/leads", headers=ctx["headers"],
                   json={"preferences": {"bedrooms": 3}})
    await api.post("/api/v1/viewings", headers=ctx["headers"], json={"unit_id": uid})

    other = await bootstrap_developer_ctx(api)
    r = await api.get(
        f"/api/v1/developer/{other['developer_id']}/leads", headers=other["headers"]
    )
    assert r.json() == []
    # and can't fetch by id
    r = await api.get(
        f"/api/v1/developer/{ctx['developer_id']}/leads", headers=ctx["headers"]
    )
    lead_id = r.json()[0]["id"]
    r = await api.get(
        f"/api/v1/developer/{other['developer_id']}/leads/{lead_id}",
        headers=other["headers"],
    )
    assert r.status_code == 404


async def test_developer_updates_lead_status(api, developer_ctx):
    ctx = developer_ctx
    _pid, uid = await _project_with_unit(api, ctx)
    await api.post("/api/v1/leads", headers=ctx["headers"], json={"preferences": {"bedrooms": 3}})
    await api.post("/api/v1/viewings", headers=ctx["headers"], json={"unit_id": uid})
    lead_id = (await api.get(f"/api/v1/developer/{ctx['developer_id']}/leads",
                             headers=ctx["headers"])).json()[0]["id"]

    r = await api.patch(
        f"/api/v1/developer/{ctx['developer_id']}/leads/{lead_id}",
        headers=ctx["headers"],
        json={"status": "won", "notes": "closed the deal"},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "won"
    assert r.json()["notes"] == "closed the deal"


async def test_save_and_unsave_unit(api, developer_ctx):
    ctx = developer_ctx
    _pid, uid = await _project_with_unit(api, ctx)

    r = await api.post(f"/api/v1/units/{uid}/save", headers=ctx["headers"])
    assert r.status_code == 201
    # idempotent
    assert (await api.post(f"/api/v1/units/{uid}/save", headers=ctx["headers"])).status_code == 201
    assert (await api.get("/api/v1/me/saved-units", headers=ctx["headers"])).json() == [uid]

    assert (await api.delete(f"/api/v1/units/{uid}/save", headers=ctx["headers"])).status_code == 204
    assert (await api.get("/api/v1/me/saved-units", headers=ctx["headers"])).json() == []


async def test_save_requires_auth(api):
    assert (await api.post("/api/v1/units/1/save")).status_code == 401


async def test_viewing_needs_target(api):
    r = await api.post("/api/v1/viewings", json={"preferred_slots": []})
    assert r.status_code == 422
