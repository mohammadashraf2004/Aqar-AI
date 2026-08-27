from __future__ import annotations

import datetime as dt

import pytest

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def _project(api, ctx, name, city, **over) -> int:
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"],
        json={"name": name, "city": city, "area": over.pop("area", city), **over},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def _unit(api, ctx, pid, number, **over) -> dict:
    body = {
        "unit_number": number,
        "property_type": over.pop("property_type", "apartment"),
        "area": over.pop("area", "150"),
        "bedrooms": over.pop("bedrooms", 3),
        "price": over.pop("price", "8000000"),
        "status": over.pop("status", "available"),
        **over,
    }
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json=body,
    )
    assert r.status_code == 201, r.text
    return r.json()


async def _plan(api, ctx, pid, unit_id, *, down, monthly):
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/payment-plans",
        headers=ctx["headers"],
        json={
            "unit_id": unit_id,
            "down_payment": str(down),
            "installment_frequency": "monthly",
            "installment_period_months": 60,
            "installment_amount": str(monthly),
        },
    )
    assert r.status_code == 201, r.text


@pytest.fixture
async def world(api, developer_ctx):
    ctx = developer_ctx
    tc = await _project(api, ctx, "Taj City", "New Cairo", area="Fifth Settlement")
    hb = await _project(api, ctx, "Hacienda", "North Coast", area="Sahel")

    good = await _unit(api, ctx, tc, "TC-1", bedrooms=3, price="8000000", area="160")
    pricey = await _unit(api, ctx, tc, "TC-2", bedrooms=3, price="14000000", area="200")
    small = await _unit(api, ctx, tc, "TC-3", bedrooms=1, price="4000000", area="70")
    reserved = await _unit(api, ctx, tc, "TC-4", bedrooms=3, price="8200000", status="reserved")
    faraway = await _unit(api, ctx, hb, "HB-1", bedrooms=3, price="8000000", area="150")

    await _plan(api, ctx, tc, good["id"], down=800000, monthly=50000)
    await _plan(api, ctx, tc, pricey["id"], down=2800000, monthly=120000)

    return {
        "ctx": ctx,
        "ids": {k: v["id"] for k, v in
                dict(good=good, pricey=pricey, small=small, reserved=reserved, faraway=faraway).items()},
    }


async def _recommend(api, prefs, **extra):
    r = await api.post("/api/v1/recommendations", json={"preferences": prefs, **extra})
    assert r.status_code == 200, r.text
    return r.json()


async def test_ranks_and_excludes_unavailable(api, world):
    res = await _recommend(
        api,
        {"budget": "10000000", "bedrooms": 3, "monthly_budget": "60000",
         "locations": ["New Cairo"]},
    )
    nums = [i["unit"]["unit_number"] for i in res["items"]]
    assert "TC-4" not in nums  # reserved never recommended
    assert nums[0] == "TC-1"  # best fit: in budget, 3BR, in New Cairo, plan fits monthly
    scores = [i["score"] for i in res["items"]]
    assert scores == sorted(scores, reverse=True)
    top = res["items"][0]
    assert "budget" in top["matched_preferences"]
    assert "location" in top["matched_preferences"]
    assert any("monthly" in r.lower() for r in top["reasons"])
    assert abs(sum(res["weights"].values()) - 1.0) < 1e-6


async def test_over_budget_unit_scores_lower(api, world):
    # explicit candidate set (e.g. "compare these two") — no search pre-filter
    ids = [world["ids"]["good"], world["ids"]["pricey"]]
    res = await _recommend(api, {"budget": "9000000", "bedrooms": 3}, unit_ids=ids)
    by_num = {i["unit"]["unit_number"]: i for i in res["items"]}
    assert by_num["TC-1"]["score"] > by_num["TC-2"]["score"]
    assert "budget" in by_num["TC-2"]["mismatched_preferences"]
    assert by_num["TC-1"]["breakdown"]["financial"] > by_num["TC-2"]["breakdown"]["financial"]


async def test_location_preference_pushes_new_cairo_above_sahel(api, world):
    res = await _recommend(api, {"bedrooms": 3, "locations": ["New Cairo"]})
    by_num = {i["unit"]["unit_number"]: i for i in res["items"]}
    assert by_num["TC-1"]["score"] > by_num["HB-1"]["score"]


async def test_explicit_unit_ids(api, world):
    ids = [world["ids"]["good"], world["ids"]["pricey"]]
    res = await _recommend(api, {"budget": "10000000"}, unit_ids=ids, limit=5)
    assert res["total_considered"] == 2
    assert {i["unit"]["id"] for i in res["items"]} == set(ids)


async def test_stale_unit_excluded(api, world):
    from sqlalchemy import update

    from models.db_schemes.unit import Unit

    old = dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc)
    sm = api._sessionmaker
    async with sm() as s:
        await s.execute(
            update(Unit).where(Unit.id == world["ids"]["good"]).values(
                availability_verified_at=old, last_verified_at=old
            )
        )
        await s.commit()
    res = await _recommend(api, {"budget": "10000000", "bedrooms": 3})
    nums = [i["unit"]["unit_number"] for i in res["items"]]
    assert "TC-1" not in nums


async def test_wants_3d_flag_matches(api, world):
    from models.db_schemes.unit import UnitVisualization

    sm = api._sessionmaker
    async with sm() as s:
        s.add(UnitVisualization(unit_id=world["ids"]["good"], has_3d=True,
                                visualization_status="available", model_format="glb"))
        await s.commit()
    res = await _recommend(api, {"bedrooms": 3, "wants_3d": True})
    top = next(i for i in res["items"] if i["unit"]["unit_number"] == "TC-1")
    assert "3d" in top["matched_preferences"]
    assert any("3D" in r for r in top["reasons"])
