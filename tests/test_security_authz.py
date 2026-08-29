"""Authorization, tenant isolation and session security (security spec §12–15, §90).

The scenarios §90 asks for, end to end over HTTP:

* user A reaching user B's data;
* developer A reaching developer B's inventory, documents, leads and analytics;
* an ordinary user calling a developer-only endpoint;
* expired, invalid and revoked tokens.

The recurring assertion is that a cross-tenant read answers **404**, not 403.
Distinguishing "not yours" from "does not exist" hands an attacker a working
resource enumerator, which is exactly what §14 is about.
"""
from __future__ import annotations

import datetime as _dt

import pytest
from tests.conftest import bootstrap_developer_ctx

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def _project_with_unit(api, ctx, name="Proj"):
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"],
        json={"name": name, "city": "New Cairo"},
    )
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json={"unit_number": f"{name}-1", "property_type": "apartment", "area": "150",
              "bedrooms": 3, "price": "8000000", "status": "available"},
    )
    assert r.status_code == 201, r.text
    return pid, r.json()["id"]


# ── multi-tenant isolation (§13) ──────────────────────────────────
async def test_developer_cannot_touch_another_developers_inventory(api, platform_admin):
    a = await bootstrap_developer_ctx(api, platform_admin)
    b = await bootstrap_developer_ctx(api, platform_admin)
    pid_a, unit_a = await _project_with_unit(api, a, "Alpha")

    # B addresses A's tenant directly: refused at the dependency, before any
    # project or unit lookup happens.
    r = await api.get(
        f"/api/v1/developer/{a['developer_id']}/projects", headers=b["headers"]
    )
    assert r.status_code == 403

    # B addresses A's project *through B's own tenant path* — the id is real,
    # but it does not belong to B.
    r = await api.patch(
        f"/api/v1/developer/{b['developer_id']}/projects/{pid_a}",
        headers=b["headers"],
        json={"name": "hijacked"},
    )
    assert r.status_code == 404

    r = await api.patch(
        f"/api/v1/developer/{b['developer_id']}/projects/{pid_a}/units/{unit_a}",
        headers=b["headers"],
        json={"price": "1"},
    )
    assert r.status_code == 404

    # ...and the price is untouched: the database stays authoritative (§73).
    r = await api.get(f"/api/v1/units/{unit_a}")
    assert r.json()["price_egp"] == "8000000.00"


async def test_developer_analytics_and_leads_are_tenant_scoped(api, platform_admin):
    a = await bootstrap_developer_ctx(api, platform_admin)
    b = await bootstrap_developer_ctx(api, platform_admin)
    _pid, unit_a = await _project_with_unit(api, a, "Alpha")

    # A buyer expressing interest in A's unit produces a lead routed to A.
    r = await api.post(
        "/api/v1/leads",
        json={"preferences": {"budget": "9000000"}, "selected_units": [unit_a]},
    )
    assert r.status_code == 201, r.text
    assert r.json()["developer_id"] == a["developer_id"]

    r = await api.get(f"/api/v1/developer/{a['developer_id']}/leads", headers=a["headers"])
    assert r.status_code == 200
    leads = r.json()
    assert len(leads) == 1
    lead_id = leads[0]["id"]

    # B's own inbox is empty, and B cannot read A's lead by id from either path.
    r = await api.get(f"/api/v1/developer/{b['developer_id']}/leads", headers=b["headers"])
    assert r.json() == []
    r = await api.get(
        f"/api/v1/developer/{b['developer_id']}/leads/{lead_id}", headers=b["headers"]
    )
    assert r.status_code == 404
    r = await api.get(
        f"/api/v1/developer/{a['developer_id']}/leads/{lead_id}", headers=b["headers"]
    )
    assert r.status_code == 403

    r = await api.get(
        f"/api/v1/developer/{a['developer_id']}/analytics", headers=b["headers"]
    )
    assert r.status_code == 403


async def test_lead_access_is_audited(api, platform_admin):
    """Reading a lead exposes a buyer's contact details, so it is logged (§81)."""
    from sqlalchemy import select

    from models.db_schemes.audit import AuditLog

    a = await bootstrap_developer_ctx(api, platform_admin)
    _pid, unit_a = await _project_with_unit(api, a, "Audited")
    r = await api.post(
        "/api/v1/leads",
        json={"preferences": {"budget": "9000000"}, "selected_units": [unit_a]},
    )
    assert r.status_code == 201, r.text
    lead_id = r.json()["id"]

    await api.get(
        f"/api/v1/developer/{a['developer_id']}/leads/{lead_id}", headers=a["headers"]
    )

    async with api._sessionmaker() as s:
        rows = (
            await s.execute(
                select(AuditLog).where(AuditLog.action == "DEVELOPER_ACCESSED_LEAD")
            )
        ).scalars().all()
    assert len(rows) == 1
    assert rows[0].resource_id == str(lead_id)
    assert rows[0].developer_id == a["developer_id"]
    assert rows[0].actor_id is not None


# ── vertical privilege escalation (§12) ───────────────────────────
async def test_plain_user_cannot_reach_developer_or_admin_endpoints(api, developer_ctx):
    import uuid

    from tests.conftest import _auth, _login, _register

    email = f"plain-{uuid.uuid4().hex[:8]}@example.com"
    await _register(api, email)
    headers = _auth(await _login(api, email))

    r = await api.get(
        f"/api/v1/developer/{developer_ctx['developer_id']}/projects", headers=headers
    )
    assert r.status_code == 403

    r = await api.post(
        "/api/v1/admin/developers", headers=headers, json={"name": "Mine", "slug": "mine"}
    )
    assert r.status_code == 403


async def test_registration_cannot_assign_its_own_role(api):
    """Mass assignment: role is decided by the backend (§17)."""
    import uuid

    email = f"escalate-{uuid.uuid4().hex[:8]}@example.com"
    r = await api.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "supersecret1",
            "role": "platform_admin",
            "is_active": True,
        },
    )
    # extra="forbid" refuses the request outright rather than ignoring the field.
    assert r.status_code == 422

    r = await api.post(
        "/api/v1/auth/register", json={"email": email, "password": "supersecret1"}
    )
    assert r.status_code == 201
    assert r.json()["role"] == "user"


async def test_membership_endpoint_will_not_grant_platform_admin(api, platform_admin):
    import uuid

    from tests.conftest import _register

    dev = await bootstrap_developer_ctx(api, platform_admin)
    email = f"member2-{uuid.uuid4().hex[:8]}@example.com"
    await _register(api, email)
    r = await api.post(
        f"/api/v1/admin/developers/{dev['developer_id']}/members",
        headers=platform_admin["headers"],
        json={"email": email, "role": "platform_admin"},
    )
    assert r.status_code == 422


# ── user-to-user isolation (§14, §80) ─────────────────────────────
async def test_user_cannot_read_another_users_saved_units_or_conversation(api):
    import uuid

    from tests.conftest import _auth, _login, _register

    users = []
    for _ in range(2):
        email = f"u-{uuid.uuid4().hex[:8]}@example.com"
        await _register(api, email)
        users.append(_auth(await _login(api, email)))
    alice, bob = users

    # Alice starts a conversation on a session id Bob can guess.
    r = await api.post(
        "/api/v1/chat", headers=alice, json={"session_id": "sess_shared", "message": "hi"}
    )
    assert r.status_code == 200

    # Bob presenting the same session id is refused — and told nothing.
    r = await api.post(
        "/api/v1/chat", headers=bob, json={"session_id": "sess_shared", "message": "hi"}
    )
    assert r.status_code == 404

    # So is an anonymous caller.
    r = await api.post(
        "/api/v1/chat", json={"session_id": "sess_shared", "message": "hi"}
    )
    assert r.status_code == 404

    # /me endpoints derive the user from the token, never from a parameter.
    assert (await api.get("/api/v1/me/saved-units", headers=alice)).json() == []
    assert (await api.get("/api/v1/me/leads", headers=bob)).json() == []


async def test_voice_session_belongs_to_the_user_who_minted_it(api, platform_admin, monkeypatch):
    import services.voice.service as vs
    from voice.gemini_live import EphemeralToken

    monkeypatch.setattr(
        vs, "mint_ephemeral_token",
        lambda **kw: EphemeralToken(
            token="t", expires_at="2099-01-01T00:00:00+00:00", model="m",
            session_id=kw["session_id"],
        ),
    )
    a = await bootstrap_developer_ctx(api, platform_admin)
    b = await bootstrap_developer_ctx(api, platform_admin)

    r = await api.post(
        "/api/v1/voice/token", headers=a["headers"], json={"session_id": "sess_a"}
    )
    assert r.status_code == 200

    # B knows the session id but it is not theirs.
    for path, body in (
        ("/api/v1/voice/tool-call", {"session_id": "sess_a", "name": "search_units", "args": {}}),
        ("/api/v1/voice/transcript", {"session_id": "sess_a", "role": "user", "text": "hi"}),
        ("/api/v1/voice/resumption", {"session_id": "sess_a", "handle": "x"}),
    ):
        r = await api.post(path, headers=b["headers"], json=body)
        assert r.status_code == 404, path

    # Anonymous callers cannot use the voice bridge at all (§6).
    r = await api.post(
        "/api/v1/voice/tool-call",
        json={"session_id": "sess_a", "name": "search_units", "args": {}},
    )
    assert r.status_code == 401


# ── token lifecycle (§9, §90) ─────────────────────────────────────
async def test_invalid_and_expired_tokens_are_rejected(api, developer_ctx):
    import datetime as dt

    from core.security import _create_token

    assert (await api.get("/api/v1/auth/me", headers={"Authorization": "Bearer nope"})).status_code == 401

    tampered = developer_ctx["headers"]["Authorization"] + "x"
    assert (await api.get("/api/v1/auth/me", headers={"Authorization": tampered})).status_code == 401

    expired = _create_token("1", "access", dt.timedelta(seconds=-10), tv=0)
    r = await api.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401

    # A refresh token is not an access token, however well-formed it is.
    from core.security import create_refresh_token

    refresh = create_refresh_token("1", token_version=0)
    r = await api.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {refresh}"})
    assert r.status_code == 401


async def test_logout_revokes_the_presented_token(api):
    import uuid

    from tests.conftest import _auth, _login, _register

    email = f"logout-{uuid.uuid4().hex[:8]}@example.com"
    await _register(api, email)
    tokens = await _login(api, email)
    headers = _auth(tokens)

    assert (await api.get("/api/v1/auth/me", headers=headers)).status_code == 200

    r = await api.post(
        "/api/v1/auth/logout", headers=headers, json={"refresh_token": tokens["refresh_token"]}
    )
    assert r.status_code == 204

    # The access token still verifies cryptographically and has not expired —
    # it is refused because its jti is on the denylist (§9).
    assert (await api.get("/api/v1/auth/me", headers=headers)).status_code == 401
    r = await api.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 401


async def test_refresh_rotates_and_a_reused_refresh_token_is_refused(api):
    import uuid

    from tests.conftest import _login, _register

    email = f"rotate-{uuid.uuid4().hex[:8]}@example.com"
    await _register(api, email)
    tokens = await _login(api, email)

    r = await api.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 200
    rotated = r.json()
    assert rotated["refresh_token"] != tokens["refresh_token"]

    # Replaying the consumed token is how a stolen one gets caught.
    r = await api.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 401

    r = await api.post("/api/v1/auth/refresh", json={"refresh_token": rotated["refresh_token"]})
    assert r.status_code == 200


async def test_password_change_invalidates_every_existing_session(api):
    import uuid

    from tests.conftest import _auth, _login, _register

    email = f"pwchange-{uuid.uuid4().hex[:8]}@example.com"
    await _register(api, email)
    phone_session = _auth(await _login(api, email))
    laptop_session = _auth(await _login(api, email))

    r = await api.post(
        "/api/v1/auth/password/change",
        headers=laptop_session,
        json={"current_password": "supersecret1", "new_password": "an-even-longer-1"},
    )
    assert r.status_code == 204

    # token_version moved, so tokens minted before the change stop validating —
    # including the one that made the change.
    assert (await api.get("/api/v1/auth/me", headers=phone_session)).status_code == 401
    assert (await api.get("/api/v1/auth/me", headers=laptop_session)).status_code == 401
    assert (await _login(api, email, "an-even-longer-1"))["access_token"]


async def test_logout_all_invalidates_other_devices(api):
    import uuid

    from tests.conftest import _auth, _login, _register

    email = f"logoutall-{uuid.uuid4().hex[:8]}@example.com"
    await _register(api, email)
    a = _auth(await _login(api, email))
    b = _auth(await _login(api, email))

    assert (await api.post("/api/v1/auth/logout-all", headers=a)).status_code == 204
    assert (await api.get("/api/v1/auth/me", headers=b)).status_code == 401


async def test_login_failures_are_audited(api):
    import uuid

    from sqlalchemy import select
    from tests.conftest import _register

    from models.db_schemes.audit import AuditLog

    email = f"audited-{uuid.uuid4().hex[:8]}@example.com"
    await _register(api, email)
    r = await api.post(
        "/api/v1/auth/login/json", json={"email": email, "password": "wrong-password"}
    )
    assert r.status_code == 401
    # The message is identical for a wrong password and an unknown address —
    # anything else enumerates accounts.
    unknown = await api.post(
        "/api/v1/auth/login/json",
        json={"email": "nobody@example.com", "password": "wrong-password"},
    )
    assert unknown.status_code == 401
    assert unknown.json()["detail"] == r.json()["detail"]

    async with api._sessionmaker() as s:
        rows = (
            await s.execute(select(AuditLog).where(AuditLog.action == "AUTH_LOGIN_FAILURE"))
        ).scalars().all()
    assert len(rows) == 2
    assert all(row.result.value == "denied" for row in rows)
    # The audit row records the attempt, never the credential.
    assert all("wrong-password" not in str(row.meta) for row in rows)


# ── MFA (§11) ─────────────────────────────────────────────────────
async def test_totp_enrolment_then_login_requires_the_code(api):
    import uuid

    from tests.conftest import _auth, _login, _register

    from core.security import totp_code

    email = f"mfa-{uuid.uuid4().hex[:8]}@example.com"
    await _register(api, email)
    headers = _auth(await _login(api, email))

    setup = (await api.post("/api/v1/auth/mfa/setup", headers=headers)).json()
    assert setup["provisioning_uri"].startswith("otpauth://totp/")
    secret = setup["secret"]

    assert (
        await api.post("/api/v1/auth/mfa/activate", headers=headers, json={"code": "000000"})
    ).status_code == 401
    assert (
        await api.post(
            "/api/v1/auth/mfa/activate", headers=headers, json={"code": totp_code(secret)}
        )
    ).status_code == 204

    # Password alone is no longer enough.
    r = await api.post(
        "/api/v1/auth/login/json", json={"email": email, "password": "supersecret1"}
    )
    assert r.status_code == 401
    assert r.json()["detail"]["mfa_required"] is True

    r = await api.post(
        "/api/v1/auth/login/json",
        json={"email": email, "password": "supersecret1", "mfa_code": totp_code(secret)},
    )
    assert r.status_code == 200
    assert r.json()["access_token"]


@pytest.mark.unit
def test_totp_rejects_a_code_from_a_distant_window():
    from core.security import generate_totp_secret, totp_code, verify_totp

    secret = generate_totp_secret()
    now = int(_dt.datetime.now(_dt.timezone.utc).timestamp())
    assert verify_totp(secret, totp_code(secret, at=now), at=now)
    # One step of drift is tolerated; ten minutes is not.
    assert verify_totp(secret, totp_code(secret, at=now - 30), at=now)
    assert not verify_totp(secret, totp_code(secret, at=now - 600), at=now)
    assert not verify_totp(secret, "abcdef", at=now)

# ── hidden inventory (§13, §66) ───────────────────────────────────
async def test_hidden_units_are_not_reachable_from_any_public_read(api, developer_ctx):
    """A developer's "do not show this" holds even when a client asks for it.

    ``UnitStatus.HIDDEN`` is commercially sensitive — a unit pulled from sale,
    mispriced, or held for a specific buyer. The public search, the public
    project listing and the public detail route must all decline, and the
    detail route must decline with 404 so it does not confirm which ids are
    hidden (§14).
    """
    ctx = developer_ctx
    pid, visible_id = await _project_with_unit(api, ctx, "Public")
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json={"unit_number": "SECRET-1", "property_type": "villa", "area": "400",
              "bedrooms": 5, "price": "50000000", "status": "hidden"},
    )
    assert r.status_code == 201, r.text
    hidden_id = r.json()["id"]

    # Search, even when the client explicitly asks for hidden units.
    r = await api.post("/api/v1/units/search", json={"statuses": ["hidden"], "limit": 100})
    assert r.status_code == 200
    assert r.json()["total"] == 0

    r = await api.post(
        "/api/v1/units/search",
        json={"statuses": ["available", "hidden"], "project_id": pid, "limit": 100},
    )
    ids = {item["unit"]["id"] for item in r.json()["items"]}
    assert visible_id in ids
    assert hidden_id not in ids

    # Public project listing.
    r = await api.get(f"/api/v1/projects/{pid}/units?status=hidden")
    assert r.json() == []
    r = await api.get(f"/api/v1/projects/{pid}/units")
    assert hidden_id not in {u["id"] for u in r.json()}

    # Public detail: 404, indistinguishable from a nonexistent unit.
    assert (await api.get(f"/api/v1/units/{hidden_id}")).status_code == 404
    assert (await api.get("/api/v1/units/99999999")).status_code == 404
    assert (await api.get(f"/api/v1/units/{visible_id}")).status_code == 200

    # The owning developer still sees it through their tenant-scoped route.
    r = await api.get(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
    )
    assert hidden_id in {u["id"] for u in r.json()}


async def test_there_is_no_request_field_that_unhides_units(api):
    """The "show hidden" switch is not reachable from a request body (§13, §17).

    It is a keyword argument on the service, so there is nothing to send. Any
    attempt to invent one is refused by ``extra="forbid"`` rather than ignored.
    """
    from schemas.search import UnitSearchRequest

    assert "include_hidden" not in UnitSearchRequest.model_fields

    for field in ("include_hidden", "show_hidden", "all_statuses"):
        r = await api.post("/api/v1/units/search", json={field: True})
        assert r.status_code == 422, field
