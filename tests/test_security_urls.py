"""URL validation and SSRF defence (security spec §32–33, §42).

Two separate risks, tested separately because they have different answers:

* a link we *store* and a client later renders — the danger is
  ``javascript:``/``data:`` becoming stored XSS;
* a URL the *backend* would fetch — the danger is reaching loopback, a private
  range, or a cloud metadata endpoint from inside the trust boundary.
"""
from __future__ import annotations

import pytest

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


# ── stored links (§33, §42) ───────────────────────────────────────
@pytest.mark.unit
@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "JavaScript:alert(1)",
        "  javascript:alert(1)  ",
        "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==",
        "file:///etc/passwd",
        "vbscript:msgbox(1)",
        "jar:http://x/!/a",
        "//evil.example.com/path",
        "not a url",
        "https://user:pass@example.com/",
        "https://example.com/\nSet-Cookie: x=1",
        "",
    ],
)
def test_dangerous_stored_urls_are_rejected(url):
    from core.urls import UrlValidationError, validate_stored_url

    with pytest.raises(UrlValidationError):
        validate_stored_url(url)


@pytest.mark.unit
def test_ordinary_https_links_are_accepted():
    from core.urls import validate_stored_url

    for url in (
        "https://tour.example.com/unit/42",
        "https://cdn.example.com/plans/a.pdf?sig=abc",
    ):
        assert validate_stored_url(url) == url


@pytest.mark.unit
def test_http_is_allowed_in_dev_and_refused_when_the_flag_is_off():
    from core.config import get_settings
    from core.urls import UrlValidationError, validate_stored_url

    settings = get_settings()
    previous = settings.URL_ALLOW_HTTP
    try:
        settings.URL_ALLOW_HTTP = True
        assert validate_stored_url("http://tour.example.com/x")
        settings.URL_ALLOW_HTTP = False
        with pytest.raises(UrlValidationError, match="https"):
            validate_stored_url("http://tour.example.com/x")
    finally:
        settings.URL_ALLOW_HTTP = previous


@pytest.mark.unit
def test_url_length_is_bounded():
    from core.urls import UrlValidationError, validate_stored_url

    with pytest.raises(UrlValidationError):
        validate_stored_url("https://example.com/" + "a" * 3000)


async def test_visualization_links_reject_script_urls_over_http(api, developer_ctx):
    ctx = developer_ctx
    pr = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"], json={"name": "Links", "city": "New Cairo"},
    )
    pid = pr.json()["id"]
    ur = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json={"unit_number": "L-1", "property_type": "apartment", "area": "150",
              "bedrooms": 3, "price": "8000000", "status": "available"},
    )
    uid = ur.json()["id"]
    url = f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units/{uid}/visualization"

    r = await api.patch(
        url, headers=ctx["headers"], json={"virtual_tour_url": "javascript:alert(document.cookie)"}
    )
    assert r.status_code == 422

    r = await api.patch(
        url, headers=ctx["headers"],
        json={"floor_plan_url": "data:text/html;base64,PHNjcmlwdD4="},
    )
    assert r.status_code == 422

    r = await api.patch(
        url, headers=ctx["headers"], json={"virtual_tour_url": "https://tour.example.com/42"}
    )
    assert r.status_code == 200
    assert r.json()["virtual_tour_url"] == "https://tour.example.com/42"


async def test_developer_website_is_validated(api, platform_admin):
    r = await api.post(
        "/api/v1/admin/developers",
        headers=platform_admin["headers"],
        json={"name": "Evil Dev", "slug": "evil", "website": "javascript:alert(1)"},
    )
    assert r.status_code == 422

    r = await api.post(
        "/api/v1/admin/developers",
        headers=platform_admin["headers"],
        json={"name": "Good Dev", "slug": "good", "website": "https://gooddev.example.com"},
    )
    assert r.status_code == 201


# ── SSRF (§32) ────────────────────────────────────────────────────
@pytest.mark.unit
@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1", "127.1.2.3", "0.0.0.0", "10.0.0.5", "172.16.0.1",
        "192.168.1.1", "169.254.169.254", "::1", "fe80::1", "fc00::1",
        "::ffff:127.0.0.1", "not-an-ip",
    ],
)
def test_private_and_link_local_addresses_are_recognised(address):
    from core.urls import is_private_address

    assert is_private_address(address)


@pytest.mark.unit
@pytest.mark.parametrize("address", ["8.8.8.8", "1.1.1.1", "2606:4700:4700::1111"])
def test_public_addresses_are_allowed(address):
    from core.urls import is_private_address

    assert not is_private_address(address)


@pytest.mark.unit
def test_fetching_is_disabled_until_a_host_is_allowlisted():
    """Default posture: the backend fetches no user-supplied URL at all (§32)."""
    from core.config import get_settings
    from core.urls import UrlValidationError, validate_fetch_url

    assert get_settings().URL_FETCH_ALLOWED_HOSTS == []
    with pytest.raises(UrlValidationError, match="disabled"):
        validate_fetch_url("https://example.com/x")


@pytest.mark.unit
def test_metadata_and_internal_hosts_are_refused_even_when_allowlisted():
    from core.config import get_settings
    from core.urls import UrlValidationError, validate_fetch_url

    settings = get_settings()
    previous = settings.URL_FETCH_ALLOWED_HOSTS
    settings.URL_FETCH_ALLOWED_HOSTS = [
        "169.254.169.254", "metadata.google.internal", "api.internal", "svc.local"
    ]
    try:
        for url in (
            "https://169.254.169.254/latest/meta-data/iam/",
            "https://metadata.google.internal/computeMetadata/v1/",
            "https://api.internal/admin",
            "https://svc.local/admin",
        ):
            with pytest.raises(UrlValidationError):
                validate_fetch_url(url)
    finally:
        settings.URL_FETCH_ALLOWED_HOSTS = previous


@pytest.mark.unit
def test_an_allowlisted_host_resolving_to_loopback_is_still_refused(monkeypatch):
    """The DNS-rebinding shape: the name is fine, the address is not (§32)."""
    import socket

    from core.config import get_settings
    from core.urls import UrlValidationError, validate_fetch_url

    settings = get_settings()
    previous = settings.URL_FETCH_ALLOWED_HOSTS
    settings.URL_FETCH_ALLOWED_HOSTS = ["tours.example.com"]
    try:
        monkeypatch.setattr(
            socket, "getaddrinfo",
            lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))],
        )
        with pytest.raises(UrlValidationError, match="non-public"):
            validate_fetch_url("https://tours.example.com/x")

        monkeypatch.setattr(
            socket, "getaddrinfo",
            lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
        )
        resolved = validate_fetch_url("https://tours.example.com/x")
        # The caller gets the addresses back so it can pin what it validated.
        assert resolved.addresses == ("93.184.216.34",)
        assert resolved.hostname == "tours.example.com"
    finally:
        settings.URL_FETCH_ALLOWED_HOSTS = previous


@pytest.mark.unit
def test_markdown_links_are_sanitised():
    """§43: AI answers and documents can carry links."""
    from core.urls import sanitize_markdown_link

    assert sanitize_markdown_link("https://example.com/a") == "https://example.com/a"
    assert sanitize_markdown_link("/units/42") == "/units/42"
    assert sanitize_markdown_link("javascript:alert(1)") is None
    assert sanitize_markdown_link("data:text/html,<script>") is None
    assert sanitize_markdown_link("//evil.example.com") is None
    assert sanitize_markdown_link("") is None
