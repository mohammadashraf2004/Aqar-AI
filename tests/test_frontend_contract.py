"""Endpoints added for the frontend MVP (CORS, analytics, preferences, images)."""
from __future__ import annotations

import io

import pytest

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


PNG_1PX = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06"
    b"\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00"
    b"\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


async def _project_unit(api, ctx):
    pr = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"], json={"name": "FE Contract", "city": "New Cairo"},
    )
    assert pr.status_code == 201, pr.text
    pid = pr.json()["id"]
    ur = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json={"unit_number": "F-1", "property_type": "apartment", "area": "150",
              "bedrooms": 3, "price": "8000000", "status": "available"},
    )
    return pid, ur.json()["id"]


async def test_cors_preflight_allowed(api):
    r = await api.options(
        "/api/v1/units",
        headers={
            "Origin": "http://localhost:8081",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert r.status_code in (200, 204)
    assert r.headers.get("access-control-allow-origin") in ("*", "http://localhost:8081")


async def test_developer_analytics_shape(api, developer_ctx):
    ctx = developer_ctx
    pid, uid = await _project_unit(api, ctx)
    await api.post(  # a reserved unit
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json={"unit_number": "F-2", "property_type": "apartment", "area": "120",
              "bedrooms": 2, "price": "6000000", "status": "reserved"},
    )
    r = await api.get(f"/api/v1/developer/{ctx['developer_id']}/analytics", headers=ctx["headers"])
    assert r.status_code == 200, r.text
    a = r.json()
    assert a["projects"] == 1
    assert a["units_total"] == 2
    assert a["units_available"] == 1
    assert a["units_reserved"] == 1
    assert a["inventory_fresh_pct"] == 100.0
    assert "leads_by_status" in a


async def test_me_preferences_roundtrip(api, developer_ctx):
    h = developer_ctx["headers"]
    empty = (await api.get("/api/v1/me/preferences", headers=h)).json()
    assert empty["locations"] == [] and empty["budget"] is None
    assert empty["delivery_preference"] == "any" and empty["wants_3d"] is False
    r = await api.patch(
        "/api/v1/me/preferences", headers=h,
        json={"budget": 10000000, "bedrooms": 3, "locations": ["New Cairo"], "wants_3d": True},
    )
    assert r.status_code == 200
    assert r.json()["budget"] == "10000000"
    assert r.json()["locations"] == ["New Cairo"]

    # merged, not replaced
    r = await api.patch("/api/v1/me/preferences", headers=h, json={"monthly_budget": 50000})
    body = r.json()
    assert body["bedrooms"] == 3 and body["monthly_budget"] == "50000"

    r = await api.get("/api/v1/auth/me", headers=h)  # persisted on the user row
    assert r.status_code == 200


async def test_me_preferences_rejects_bad_shape(api, developer_ctx):
    r = await api.patch(
        "/api/v1/me/preferences", headers=developer_ctx["headers"],
        json={"bedrooms": 999},
    )
    assert r.status_code == 422


async def test_project_and_unit_image_upload(api, developer_ctx):
    ctx = developer_ctx
    pid, uid = await _project_unit(api, ctx)

    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/images",
        headers=ctx["headers"],
        files={"file": ("hero.png", io.BytesIO(PNG_1PX), "image/png")},
    )
    assert r.status_code == 201, r.text
    keys = r.json()
    assert len(keys) == 1 and keys[0].startswith("images/projects/")

    # exposed as resolvable URLs on the public project payload
    r = await api.get(f"/api/v1/projects/{pid}")
    proj = r.json()
    assert len(proj["image_urls"]) == 1
    img_url = proj["image_urls"][0]
    r = await api.get(img_url)  # local-storage serve route
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/")

    # unit image
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units/{uid}/images",
        headers=ctx["headers"],
        files={"file": ("u.png", io.BytesIO(PNG_1PX), "image/png")},
    )
    assert r.status_code == 201
    r = await api.get(f"/api/v1/units/{uid}")
    assert len(r.json()["image_urls"]) == 1

    # delete
    r = await api.request(
        "DELETE",
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/images",
        headers=ctx["headers"], params={"key": keys[0]},
    )
    assert r.status_code == 200 and r.json() == []


async def test_image_rejects_non_image(api, developer_ctx):
    ctx = developer_ctx
    pid, _uid = await _project_unit(api, ctx)
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/images",
        headers=ctx["headers"],
        files={"file": ("x.exe", io.BytesIO(b"MZ..."), "application/octet-stream")},
    )
    assert r.status_code == 422


async def test_me_viewings(api, developer_ctx):
    ctx = developer_ctx
    _pid, uid = await _project_unit(api, ctx)
    await api.post("/api/v1/viewings", headers=ctx["headers"], json={"unit_id": uid})
    r = await api.get("/api/v1/me/viewings", headers=ctx["headers"])
    assert r.status_code == 200 and len(r.json()) == 1
    assert r.json()[0]["unit_id"] == uid
