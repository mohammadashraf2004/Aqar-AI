from __future__ import annotations

import io

import pytest

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def _make_project(api, ctx, **over) -> int:
    body = {"name": "Palm Hills New Cairo", "city": "New Cairo", "area": "Fifth Settlement", **over}
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects", headers=ctx["headers"], json=body
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def test_project_and_unit_crud_sets_verification(api, developer_ctx):
    ctx = developer_ctx
    pid = await _make_project(api, ctx)

    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json={
            "unit_number": "A-102",
            "property_type": "apartment",
            "area": "145",
            "bedrooms": 3,
            "price": "8200000",
            "status": "available",
        },
    )
    assert r.status_code == 201, r.text
    unit = r.json()
    assert unit["price_piastres"] == 820_000_000
    assert unit["price_egp"] == "8200000.00"
    assert unit["verification_source"] == "manual_admin"
    assert unit["availability_verified_at"] is not None
    assert unit["price_verified_at"] is not None

    # public read
    r = await api.get(f"/api/v1/units/{unit['id']}")
    assert r.status_code == 200 and r.json()["unit_number"] == "A-102"

    # price update re-stamps price_verified_at
    old_price_ts = unit["price_verified_at"]
    r = await api.patch(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units/{unit['id']}",
        headers=ctx["headers"],
        json={"price": "8500000"},
    )
    assert r.status_code == 200
    assert r.json()["price_piastres"] == 850_000_000
    assert r.json()["price_verified_at"] >= old_price_ts


async def test_duplicate_unit_number_rejected(api, developer_ctx):
    ctx = developer_ctx
    pid = await _make_project(api, ctx)
    body = {
        "unit_number": "B-1", "property_type": "villa", "area": "300", "price": "20000000"
    }
    r1 = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"], json=body,
    )
    assert r1.status_code == 201
    r2 = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"], json=body,
    )
    assert r2.status_code == 409


async def test_cannot_touch_another_developers_project(api, developer_ctx):
    ctx = developer_ctx
    pid = await _make_project(api, ctx)
    # a second developer + member
    other = await _second_developer(api)
    r = await api.post(
        f"/api/v1/developer/{other['developer_id']}/projects/{pid}/units",
        headers=other["headers"],
        json={"unit_number": "X", "property_type": "apartment", "area": "100", "price": "1"},
    )
    # pid belongs to ctx, not `other`. 404, not 403: a different status for
    # "exists but not yours" would let one developer enumerate another's
    # project ids (§14).
    assert r.status_code == 404


CSV = """unit_number,type,area,bedrooms,price,status,finishing,delivery
A-1,apartment,120,2,"6,500,000",available,fully finished,2027-06-01
A-2,شقة,90,2,5.4M,محجوز,semi finished,Q3 2027
A-1,apartment,121,2,6600000,available,,2027-06-01
BAD,apartment,-5,2,notaprice,available,,
A-3,spaceship,100,2,1000000,available,,
"""


async def test_excel_import_preview_then_commit(api, developer_ctx):
    ctx = developer_ctx
    pid = await _make_project(api, ctx)
    files = {"file": ("units.csv", io.BytesIO(CSV.encode()), "text/csv")}

    # preview (dry run)
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/inventory/import?dry_run=true",
        headers=ctx["headers"],
        files=files,
    )
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["committed"] is False
    assert rep["total"] == 5
    assert rep["imported"] == 2      # A-1, A-2
    assert rep["duplicated"] == 1    # second A-1
    assert rep["invalid"] == 2       # BAD (area+price), A-3 (bad type)
    # nothing written yet
    r = await api.get(f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
                      headers=ctx["headers"])
    assert r.json() == []

    # commit
    files = {"file": ("units.csv", io.BytesIO(CSV.encode()), "text/csv")}
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/inventory/import?dry_run=false",
        headers=ctx["headers"],
        files=files,
    )
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["committed"] is True and rep["imported"] == 2
    r = await api.get(f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
                      headers=ctx["headers"])
    nums = sorted(u["unit_number"] for u in r.json())
    assert nums == ["A-1", "A-2"]
    a2 = next(u for u in r.json() if u["unit_number"] == "A-2")
    assert a2["status"] == "reserved"  # 'محجوز'
    assert a2["price_piastres"] == 540_000_000  # 5.4M
    assert a2["verification_source"] == "excel_upload"


async def test_excel_reimport_updates_existing(api, developer_ctx):
    ctx = developer_ctx
    pid = await _make_project(api, ctx)
    csv1 = "unit_number,type,area,price\nU-1,apartment,100,1000000\n"
    csv2 = "unit_number,type,area,price\nU-1,apartment,100,1250000\n"
    for csv in (csv1, csv2):
        files = {"file": ("u.csv", io.BytesIO(csv.encode()), "text/csv")}
        r = await api.post(
            f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/inventory/import?dry_run=false",
            headers=ctx["headers"], files=files,
        )
        assert r.status_code == 200, r.text
    r = await api.get(f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
                      headers=ctx["headers"])
    assert r.json()[0]["price_piastres"] == 125_000_000


async def _second_developer(api):
    import uuid

    from sqlalchemy import update

    from core.enums import UserRole
    from models.db_schemes.user import User

    # bootstrap a platform admin inline
    admin_email = f"padm-{uuid.uuid4().hex[:8]}@example.com"
    await api.post("/api/v1/auth/register", json={"email": admin_email, "password": "supersecret1"})
    sm = api._sessionmaker
    async with sm() as s:
        await s.execute(update(User).where(User.email == admin_email).values(role=UserRole.PLATFORM_ADMIN))
        await s.commit()
    at = (await api.post("/api/v1/auth/login/json",
                         json={"email": admin_email, "password": "supersecret1"})).json()
    ah = {"Authorization": f"Bearer {at['access_token']}"}
    slug = f"dev2-{uuid.uuid4().hex[:8]}"
    dev_id = (await api.post("/api/v1/admin/developers", headers=ah,
                             json={"name": slug, "slug": slug})).json()["id"]
    mem = f"m2-{uuid.uuid4().hex[:8]}@example.com"
    await api.post("/api/v1/auth/register", json={"email": mem, "password": "supersecret1"})
    await api.post(f"/api/v1/admin/developers/{dev_id}/members", headers=ah,
                   json={"email": mem, "role": "developer_admin"})
    mt = (await api.post("/api/v1/auth/login/json",
                         json={"email": mem, "password": "supersecret1"})).json()
    return {"developer_id": dev_id, "headers": {"Authorization": f"Bearer {mt['access_token']}"}}
