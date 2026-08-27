from __future__ import annotations

import pytest

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


# New Cairo ~ (30.03, 31.47); North Coast ~ (31.05, 28.60)
NEW_CAIRO = {"latitude": 30.03, "longitude": 31.47}
NORTH_COAST = {"latitude": 31.05, "longitude": 28.60}


async def _project(api, ctx, name, **over) -> int:
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"],
        json={"name": name, "city": over.pop("city", "New Cairo"), **over},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def _unit(api, ctx, pid, number, **over):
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


@pytest.fixture
async def catalog(api, developer_ctx):
    ctx = developer_ctx
    tc = await _project(api, ctx, "Taj City", city="New Cairo", area="Fifth Settlement", **NEW_CAIRO,
                        description="compound near AUC with lagoon and clubhouse",
                        amenities=["pool", "gym", "lagoon"])
    hp = await _project(api, ctx, "Hacienda Bay", city="Sidi Abdelrahman", area="North Coast", **NORTH_COAST)

    await _unit(api, ctx, tc, "TC-1", bedrooms=3, price="8200000", area="150", view="lagoon")
    await _unit(api, ctx, tc, "TC-2", bedrooms=2, price="5000000", area="110")
    await _unit(api, ctx, tc, "TC-3", bedrooms=4, price="15000000", area="240", status="reserved")
    await _unit(api, ctx, tc, "TC-4", bedrooms=3, price="9500000", area="165", property_type="duplex")
    await _unit(api, ctx, hp, "HB-1", bedrooms=3, price="7000000", area="140", property_type="chalet")
    return {"ctx": ctx, "taj_city": tc, "hacienda": hp}


async def _search(api, **body):
    r = await api.post("/api/v1/units/search", json=body)
    assert r.status_code == 200, r.text
    return r.json()


async def test_default_excludes_non_available(api, catalog):
    res = await _search(api)
    nums = {i["unit"]["unit_number"] for i in res["items"]}
    assert "TC-3" not in nums  # reserved
    assert res["total"] == 4


async def test_filter_bedrooms_and_price(api, catalog):
    res = await _search(api, bedrooms=3, max_price="9000000")
    nums = sorted(i["unit"]["unit_number"] for i in res["items"])
    assert nums == ["HB-1", "TC-1"]


async def test_filter_city(api, catalog):
    res = await _search(api, city="New Cairo")
    assert {i["project"]["name"] for i in res["items"]} == {"Taj City"}


async def test_filter_property_type(api, catalog):
    res = await _search(api, property_type=["duplex"])
    assert [i["unit"]["unit_number"] for i in res["items"]] == ["TC-4"]


async def test_radius_search_new_cairo_only(api, catalog):
    res = await _search(api, latitude=NEW_CAIRO["latitude"], longitude=NEW_CAIRO["longitude"], radius_km=25)
    projects = {i["project"]["name"] for i in res["items"]}
    assert projects == {"Taj City"}
    assert all(i["distance_km"] is not None for i in res["items"])
    # widen to cover the whole country
    res = await _search(api, latitude=NEW_CAIRO["latitude"], longitude=NEW_CAIRO["longitude"], radius_km=400)
    assert {i["project"]["name"] for i in res["items"]} == {"Taj City", "Hacienda Bay"}


async def test_fulltext_query_matches_unit_or_project(api, catalog):
    res = await _search(api, query="lagoon")
    nums = {i["unit"]["unit_number"] for i in res["items"]}
    assert "TC-1" in nums  # unit has view=lagoon; project mentions lagoon
    assert all(i["relevance"] is not None for i in res["items"])


async def test_has_3d_filter(api, catalog):
    # nothing has 3D yet
    res = await _search(api, has_3d=True)
    assert res["total"] == 0
    res = await _search(api, has_3d=False)
    assert res["total"] == 4


async def test_sort_price_asc(api, catalog):
    res = await _search(api, sort="price_asc")
    prices = [i["unit"]["price_piastres"] for i in res["items"]]
    assert prices == sorted(prices)


async def test_combination_query(api, catalog):
    res = await _search(
        api,
        city="New Cairo",
        bedrooms=3,
        min_price="8000000",
        max_price="10000000",
        sort="price_asc",
    )
    assert [i["unit"]["unit_number"] for i in res["items"]] == ["TC-1", "TC-4"]


async def test_availability_label_present(api, catalog):
    res = await _search(api)
    assert all("erif" in i["availability_label"].lower() or "confirm" in i["availability_label"].lower()
               or "available" in i["availability_label"].lower() for i in res["items"])
