"""Team management: roster, invitations, role changes (security spec §12, §13, §17).

The interesting assertions here are the refusals. Granting access is easy to get
right; what makes this feature safe is that it will not let a tenant admin
escalate to the platform, reach another tenant's roster, strand an organisation
with no administrator, or turn a leaked invitation link into control of an
account that already exists.
"""
from __future__ import annotations

import uuid

import pytest
from tests.conftest import _auth, _login, _register, bootstrap_developer_ctx

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _email(prefix: str = "invitee") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}@example.com"


async def _invite(api, ctx, email: str, role: str = "developer_sales") -> dict:
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/invitations",
        headers=ctx["headers"],
        json={"email": email, "role": role},
    )
    assert r.status_code == 201, r.text
    return r.json()


async def _accept(api, token: str, **body):
    return await api.post("/api/v1/invitations/accept", json={"token": token, **body})


# ── roster ────────────────────────────────────────────────────────
async def test_roster_lists_the_founding_admin(api, platform_admin):
    ctx = await bootstrap_developer_ctx(api, platform_admin)
    r = await api.get(
        f"/api/v1/developer/{ctx['developer_id']}/members", headers=ctx["headers"]
    )
    assert r.status_code == 200, r.text
    rows = r.json()
    assert [m["email"] for m in rows] == [ctx["email"]]
    assert rows[0]["role"] == "developer_admin"


async def test_roster_is_not_readable_across_tenants(api, platform_admin):
    a = await bootstrap_developer_ctx(api, platform_admin)
    b = await bootstrap_developer_ctx(api, platform_admin)
    r = await api.get(f"/api/v1/developer/{a['developer_id']}/members", headers=b["headers"])
    assert r.status_code == 403


# ── the invitation lifecycle ──────────────────────────────────────
async def test_invite_then_accept_creates_a_scoped_member(api, platform_admin):
    ctx = await bootstrap_developer_ctx(api, platform_admin)
    email = _email()
    created = await _invite(api, ctx, email)
    assert created["invitation"]["email"] == email

    # The invitee sees who is asking and what for, without authenticating.
    r = await api.post("/api/v1/invitations/preview", json={"token": created["token"]})
    assert r.status_code == 200, r.text
    preview = r.json()
    assert preview["email"] == email
    assert preview["role"] == "developer_sales"
    assert preview["account_exists"] is False

    r = await _accept(api, created["token"], password="brand-new-pass-1", full_name="Nour")
    assert r.status_code == 200, r.text
    tokens = r.json()

    # Accepting signs them in, and the membership is immediately usable.
    me = await api.get("/api/v1/auth/me", headers=_auth(tokens))
    assert me.status_code == 200
    assert me.json()["memberships"] == [
        {"developer_id": ctx["developer_id"], "role": "developer_sales"}
    ]
    r = await api.get(
        f"/api/v1/developer/{ctx['developer_id']}/projects", headers=_auth(tokens)
    )
    assert r.status_code == 200


async def test_a_token_works_once(api, platform_admin):
    ctx = await bootstrap_developer_ctx(api, platform_admin)
    created = await _invite(api, ctx, _email())
    assert (await _accept(api, created["token"], password="brand-new-pass-1")).status_code == 200
    # Spent, and indistinguishable from a token that never existed (§14).
    again = await _accept(api, created["token"], password="brand-new-pass-1")
    assert again.status_code == 404


async def test_revoked_and_unknown_tokens_answer_identically(api, platform_admin):
    ctx = await bootstrap_developer_ctx(api, platform_admin)
    created = await _invite(api, ctx, _email())
    r = await api.delete(
        f"/api/v1/developer/{ctx['developer_id']}/invitations/{created['invitation']['id']}",
        headers=ctx["headers"],
    )
    assert r.status_code == 204

    revoked = await api.post("/api/v1/invitations/preview", json={"token": created["token"]})
    nonsense = await api.post("/api/v1/invitations/preview", json={"token": "z" * 43})
    assert revoked.status_code == nonsense.status_code == 404
    # Same wording, not just the same status — the message must not leak which
    # of the two it was. (``request_id`` differs per request by design.)
    assert revoked.json()["detail"] == nonsense.json()["detail"]


async def test_reissue_replaces_the_old_link(api, platform_admin):
    ctx = await bootstrap_developer_ctx(api, platform_admin)
    created = await _invite(api, ctx, _email())
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}"
        f"/invitations/{created['invitation']['id']}/reissue",
        headers=ctx["headers"],
    )
    assert r.status_code == 200, r.text
    fresh = r.json()["token"]
    assert fresh != created["token"]

    # A link that escaped is replaceable, not merely re-sendable.
    assert (
        await api.post("/api/v1/invitations/preview", json={"token": created["token"]})
    ).status_code == 404
    assert (
        await api.post("/api/v1/invitations/preview", json={"token": fresh})
    ).status_code == 200


async def test_pending_list_hides_spent_invitations(api, platform_admin):
    ctx = await bootstrap_developer_ctx(api, platform_admin)
    kept = await _invite(api, ctx, _email("kept"))
    spent = await _invite(api, ctx, _email("spent"))
    await _accept(api, spent["token"], password="brand-new-pass-1")

    r = await api.get(
        f"/api/v1/developer/{ctx['developer_id']}/invitations", headers=ctx["headers"]
    )
    assert r.status_code == 200
    assert [i["id"] for i in r.json()] == [kept["invitation"]["id"]]


async def test_duplicate_invitations_are_refused(api, platform_admin):
    ctx = await bootstrap_developer_ctx(api, platform_admin)
    email = _email()
    await _invite(api, ctx, email)
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/invitations",
        headers=ctx["headers"],
        json={"email": email, "role": "developer_sales"},
    )
    assert r.status_code == 409


async def test_cannot_invite_an_existing_member(api, platform_admin):
    ctx = await bootstrap_developer_ctx(api, platform_admin)
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/invitations",
        headers=ctx["headers"],
        json={"email": ctx["email"], "role": "developer_sales"},
    )
    assert r.status_code == 409


# ── the link is not a credential for someone else's account (§13) ─
async def test_existing_account_must_sign_in_to_accept(api, platform_admin):
    ctx = await bootstrap_developer_ctx(api, platform_admin)
    email = _email("already")
    await _register(api, email)
    created = await _invite(api, ctx, email)

    r = await api.post("/api/v1/invitations/preview", json={"token": created["token"]})
    assert r.json()["account_exists"] is True

    # Holding the link is not enough...
    anonymous = await _accept(api, created["token"])
    assert anonymous.status_code == 401

    # ...nor is being signed in as somebody else.
    other = _email("other")
    await _register(api, other)
    wrong = await api.post(
        "/api/v1/invitations/accept",
        headers=_auth(await _login(api, other)),
        json={"token": created["token"]},
    )
    assert wrong.status_code == 401

    # The invitee themself can.
    right = await api.post(
        "/api/v1/invitations/accept",
        headers=_auth(await _login(api, email)),
        json={"token": created["token"]},
    )
    assert right.status_code == 200, right.text


# ── privilege containment (§12, §17) ──────────────────────────────
async def test_tenant_admin_cannot_mint_platform_admin(api, platform_admin):
    ctx = await bootstrap_developer_ctx(api, platform_admin)
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/invitations",
        headers=ctx["headers"],
        json={"email": _email(), "role": "platform_admin"},
    )
    assert r.status_code == 422


async def test_sales_cannot_manage_the_team(api, platform_admin):
    ctx = await bootstrap_developer_ctx(api, platform_admin)
    created = await _invite(api, ctx, _email("sales"))
    tokens = (await _accept(api, created["token"], password="brand-new-pass-1")).json()
    sales = _auth(tokens)

    # Sales sees the roster, but every mutation is admin-only.
    assert (
        await api.get(f"/api/v1/developer/{ctx['developer_id']}/members", headers=sales)
    ).status_code == 200
    assert (
        await api.post(
            f"/api/v1/developer/{ctx['developer_id']}/invitations",
            headers=sales,
            json={"email": _email(), "role": "developer_admin"},
        )
    ).status_code == 403
    assert (
        await api.get(f"/api/v1/developer/{ctx['developer_id']}/invitations", headers=sales)
    ).status_code == 403


async def test_invitations_are_not_reachable_across_tenants(api, platform_admin):
    a = await bootstrap_developer_ctx(api, platform_admin)
    b = await bootstrap_developer_ctx(api, platform_admin)
    created = await _invite(api, a, _email())
    inv_id = created["invitation"]["id"]

    # B addressing A's tenant is refused at the dependency...
    assert (
        await api.delete(
            f"/api/v1/developer/{a['developer_id']}/invitations/{inv_id}", headers=b["headers"]
        )
    ).status_code == 403
    # ...and A's invitation id is a 404 inside B's own tenant, not a 403 —
    # otherwise the response enumerates invitations platform-wide (§14).
    assert (
        await api.delete(
            f"/api/v1/developer/{b['developer_id']}/invitations/{inv_id}", headers=b["headers"]
        )
    ).status_code == 404


# ── never strand a tenant without an admin ────────────────────────
async def test_last_admin_cannot_be_demoted_or_removed(api, platform_admin):
    ctx = await bootstrap_developer_ctx(api, platform_admin)
    roster = (
        await api.get(f"/api/v1/developer/{ctx['developer_id']}/members", headers=ctx["headers"])
    ).json()
    own_id = roster[0]["id"]

    # Self-service is refused outright: changing your own role is the classic
    # way to lock an organisation out of its own tenant.
    r = await api.patch(
        f"/api/v1/developer/{ctx['developer_id']}/members/{own_id}",
        headers=ctx["headers"],
        json={"role": "developer_sales"},
    )
    assert r.status_code == 409
    r = await api.delete(
        f"/api/v1/developer/{ctx['developer_id']}/members/{own_id}", headers=ctx["headers"]
    )
    assert r.status_code == 409


async def test_second_admin_may_be_demoted_but_not_the_last_one(api, platform_admin):
    ctx = await bootstrap_developer_ctx(api, platform_admin)
    created = await _invite(api, ctx, _email("second"), role="developer_admin")
    second = (await _accept(api, created["token"], password="brand-new-pass-1")).json()
    second_headers = _auth(second)

    roster = (
        await api.get(f"/api/v1/developer/{ctx['developer_id']}/members", headers=ctx["headers"])
    ).json()
    by_email = {m["email"]: m for m in roster}
    founder_id = by_email[ctx["email"]]["id"]

    # With two admins, the second may demote the founder.
    r = await api.patch(
        f"/api/v1/developer/{ctx['developer_id']}/members/{founder_id}",
        headers=second_headers,
        json={"role": "developer_sales"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["role"] == "developer_sales"

    # The founder has lost the admin routes with no re-login needed —
    # authorization re-reads memberships every request.
    assert (
        await api.get(
            f"/api/v1/developer/{ctx['developer_id']}/invitations", headers=ctx["headers"]
        )
    ).status_code == 403

    # And now the remaining admin is the last one.
    roster = (
        await api.get(
            f"/api/v1/developer/{ctx['developer_id']}/members", headers=second_headers
        )
    ).json()
    second_id = next(m["id"] for m in roster if m["role"] == "developer_admin")
    founder_headers = ctx["headers"]
    del founder_headers  # the founder can no longer act; use the platform admin instead
    r = await api.delete(
        f"/api/v1/developer/{ctx['developer_id']}/members/{second_id}",
        headers=platform_admin["headers"],
    )
    assert r.status_code == 409


async def test_removing_a_member_revokes_access_immediately(api, platform_admin):
    ctx = await bootstrap_developer_ctx(api, platform_admin)
    created = await _invite(api, ctx, _email("temp"))
    tokens = (await _accept(api, created["token"], password="brand-new-pass-1")).json()
    member_headers = _auth(tokens)
    assert (
        await api.get(f"/api/v1/developer/{ctx['developer_id']}/projects", headers=member_headers)
    ).status_code == 200

    roster = (
        await api.get(f"/api/v1/developer/{ctx['developer_id']}/members", headers=ctx["headers"])
    ).json()
    target = next(m["id"] for m in roster if m["role"] == "developer_sales")
    r = await api.delete(
        f"/api/v1/developer/{ctx['developer_id']}/members/{target}", headers=ctx["headers"]
    )
    assert r.status_code == 204

    # Their access token is still cryptographically valid; it just no longer
    # opens this tenant, because the membership is gone.
    assert (
        await api.get(f"/api/v1/developer/{ctx['developer_id']}/projects", headers=member_headers)
    ).status_code == 403
    me = await api.get("/api/v1/auth/me", headers=member_headers)
    assert me.status_code == 200
    assert me.json()["memberships"] == []
    # The platform-level role falls back rather than leaving a stale claim.
    assert me.json()["role"] == "user"
