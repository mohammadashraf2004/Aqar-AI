from __future__ import annotations

import io

import pytest

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


GLB = b"glTF" + b"\x02\x00\x00\x00" + b"\x00" * 200  # minimal fake binary glTF


async def _unit(api, ctx):
    pr = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"], json={"name": "Viz Project", "city": "New Cairo"},
    )
    assert pr.status_code == 201, pr.text
    pid = pr.json()["id"]
    ur = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json={"unit_number": "A-1", "property_type": "apartment", "area": "150",
              "bedrooms": 3, "price": "8000000", "status": "available"},
    )
    return pid, ur.json()["id"]


async def test_upload_glb_sets_has_3d_and_is_searchable(api, developer_ctx):
    ctx = developer_ctx
    pid, uid = await _unit(api, ctx)

    files = {"file": ("unit.glb", io.BytesIO(GLB), "model/gltf-binary")}
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units/{uid}/visualization/model",
        headers=ctx["headers"], files=files,
    )
    assert r.status_code == 201, r.text
    v = r.json()
    assert v["has_3d"] is True
    assert v["model_format"] == "glb"
    assert v["model_url"]

    # unit detail now reports 3D
    d = (await api.get(f"/api/v1/units/{uid}")).json()
    assert d["has_3d"] is True

    # has_3d search filter finds it
    res = (await api.post("/api/v1/units/search", json={"has_3d": True})).json()
    assert uid in [i["unit"]["id"] for i in res["items"]]
    res_no = (await api.post("/api/v1/units/search", json={"has_3d": False})).json()
    assert uid not in [i["unit"]["id"] for i in res_no["items"]]


async def test_chat_3d_preference_filters(api, developer_ctx):
    ctx = developer_ctx
    pid, uid = await _unit(api, ctx)
    # a second unit WITHOUT 3d
    await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json={"unit_number": "A-2", "property_type": "apartment", "area": "150",
              "bedrooms": 3, "price": "8000000", "status": "available"},
    )
    files = {"file": ("unit.glb", io.BytesIO(GLB), "model/gltf-binary")}
    await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units/{uid}/visualization/model",
        headers=ctx["headers"], files=files,
    )
    r = await api.post("/api/v1/chat", json={"message": "عايز شقة 3 أوض يكون لها 3D"})
    body = r.json()
    assert body["preferences"]["wants_3d"] is True
    got = [u["unit_number"] for u in body["property_result"]["search"]["units"]]
    assert got == ["A-1"]  # only the 3D one


async def test_reject_bad_format_and_bad_magic(api, developer_ctx):
    ctx = developer_ctx
    pid, uid = await _unit(api, ctx)
    base = f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units/{uid}/visualization/model"

    r = await api.post(base, headers=ctx["headers"],
                       files={"file": ("x.obj", io.BytesIO(b"blah"), "text/plain")})
    assert r.status_code == 422

    r = await api.post(base, headers=ctx["headers"],
                       files={"file": ("x.glb", io.BytesIO(b"NOPE" + b"\x00" * 100), "model/gltf-binary")})
    assert r.status_code == 422


async def test_links_and_delete(api, developer_ctx):
    ctx = developer_ctx
    pid, uid = await _unit(api, ctx)
    base = f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units/{uid}/visualization"

    r = await api.patch(base, headers=ctx["headers"],
                        json={"floor_plan_url": "https://cdn/x/floor.png"})
    assert r.status_code == 200
    assert r.json()["floor_plan_url"].endswith("floor.png")
    assert r.json()["visualization_status"] == "available"

    files = {"file": ("u.glb", io.BytesIO(GLB), "model/gltf-binary")}
    await api.post(base + "/model", headers=ctx["headers"], files=files)

    r = await api.delete(base, headers=ctx["headers"])
    assert r.status_code == 204
    assert (await api.get(f"/api/v1/units/{uid}")).json()["has_3d"] is False
