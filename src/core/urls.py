"""URL validation and SSRF defence (security spec §32–33).

Two related but different jobs:

* :func:`validate_stored_url` — a developer-supplied link that we merely *store*
  and later hand to a browser (``virtual_tour_url``, ``floor_plan_url``,
  developer ``website``). The risk here is client-side: ``javascript:`` and
  ``data:`` URLs turn a stored field into stored XSS the moment some client
  renders it as a link (§33, §42).
* :func:`validate_fetch_url` — a URL the *backend* would request. The risk here
  is SSRF: reaching loopback, private ranges, link-local, or a cloud metadata
  endpoint from inside the trust boundary (§32). Nothing in the codebase
  fetches user URLs today; this is the gate any such feature must pass through,
  and it is allowlist-first — with ``URL_FETCH_ALLOWED_HOSTS`` empty (the
  default) every fetch is refused.

DNS rebinding: :func:`validate_fetch_url` resolves the hostname and checks every
returned address, but a name can resolve differently between validation and the
actual request. A fetcher must therefore also pin the address it validated
(connect by IP with an explicit ``Host`` header), which is why this module hands
back the resolved addresses rather than just a boolean.
"""
from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

from core.config import get_settings

ALLOWED_STORED_SCHEMES = ("https", "http")

# Schemes that execute or inline content rather than locating it.
DANGEROUS_SCHEMES = (
    "javascript",
    "data",
    "file",
    "vbscript",
    "blob",
    "about",
    "ftp",
    "gopher",
    "jar",
    "ws",
    "wss",
)

# Well-known instance metadata services — the classic SSRF prize (§32).
METADATA_HOSTS = {
    "169.254.169.254",
    "metadata.google.internal",
    "metadata.goog",
    "instance-data",
    "100.100.100.200",
}

MAX_URL_LENGTH = 2048


class UrlValidationError(ValueError):
    """Raised for a URL that must not be stored or fetched."""


@dataclass(frozen=True)
class ResolvedUrl:
    url: str
    hostname: str
    port: int
    addresses: tuple[str, ...]


def _split(raw: str):
    if not raw or not raw.strip():
        raise UrlValidationError("empty url")
    url = raw.strip()
    if len(url) > MAX_URL_LENGTH:
        raise UrlValidationError(f"url exceeds {MAX_URL_LENGTH} characters")
    if any(c in url for c in ("\n", "\r", "\t", "\x00")):
        raise UrlValidationError("url contains control characters")
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    if scheme in DANGEROUS_SCHEMES:
        raise UrlValidationError(f"scheme {scheme!r} is not allowed")
    if not scheme:
        raise UrlValidationError("url must be absolute and include a scheme")
    return url, parts, scheme


def validate_stored_url(raw: str, *, field: str = "url") -> str:
    """Validate a link that will be stored and later rendered by a client.

    Requires an absolute ``https://`` URL (``http://`` only where
    ``URL_ALLOW_HTTP`` is on, i.e. never in production) with a real hostname.
    Returns the normalised URL.
    """
    try:
        url, parts, scheme = _split(raw)
    except UrlValidationError as exc:
        raise UrlValidationError(f"{field}: {exc}") from None

    if scheme not in ALLOWED_STORED_SCHEMES:
        raise UrlValidationError(f"{field}: scheme {scheme!r} is not allowed; use https")
    if scheme == "http" and not get_settings().URL_ALLOW_HTTP:
        raise UrlValidationError(f"{field}: must use https")
    host = (parts.hostname or "").lower()
    if not host:
        raise UrlValidationError(f"{field}: url has no hostname")
    if "@" in (parts.netloc or ""):
        raise UrlValidationError(f"{field}: credentials in url are not allowed")
    if host in METADATA_HOSTS:
        raise UrlValidationError(f"{field}: host is not allowed")
    return url


def is_private_address(addr: str) -> bool:
    """True for anything that must never be reachable from a user-supplied URL."""
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return True  # unparseable → treat as unsafe
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or (ip.version == 6 and ip.ipv4_mapped is not None and is_private_address(str(ip.ipv4_mapped)))
    )


def validate_fetch_url(raw: str, *, field: str = "url") -> ResolvedUrl:
    """Validate a URL the backend is about to request (§32).

    Allowlist-first: the host must appear in ``URL_FETCH_ALLOWED_HOSTS``. Then
    every address the host resolves to is checked, so an allowlisted name that
    resolves to ``127.0.0.1`` is still refused.
    """
    s = get_settings()
    url, parts, scheme = _split(raw)
    if scheme != "https" and not (scheme == "http" and s.URL_ALLOW_HTTP):
        raise UrlValidationError(f"{field}: only https URLs may be fetched")

    host = (parts.hostname or "").lower()
    if not host:
        raise UrlValidationError(f"{field}: url has no hostname")
    if "@" in (parts.netloc or ""):
        raise UrlValidationError(f"{field}: credentials in url are not allowed")
    if host in METADATA_HOSTS or host.endswith(".internal") or host.endswith(".local"):
        raise UrlValidationError(f"{field}: host is not allowed")

    allowed = {h.lower() for h in s.URL_FETCH_ALLOWED_HOSTS}
    if not allowed:
        raise UrlValidationError(
            f"{field}: outbound fetching is disabled (URL_FETCH_ALLOWED_HOSTS is empty)"
        )
    if host not in allowed and not any(host.endswith("." + h) for h in allowed):
        raise UrlValidationError(f"{field}: host {host!r} is not on the fetch allowlist")

    port = parts.port or (443 if scheme == "https" else 80)
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise UrlValidationError(f"{field}: hostname does not resolve") from exc

    addresses = tuple({info[4][0] for info in infos})
    if not addresses:
        raise UrlValidationError(f"{field}: hostname does not resolve")
    for addr in addresses:
        if is_private_address(addr):
            raise UrlValidationError(
                f"{field}: resolves to a non-public address and cannot be fetched"
            )
    return ResolvedUrl(url=url, hostname=host, port=port, addresses=addresses)


def sanitize_markdown_link(raw: str) -> str | None:
    """Return a link safe to render in Markdown, or ``None`` to drop it (§43).

    AI answers and document text can carry links; anything that is not a plain
    http(s) URL or a relative path is discarded rather than escaped.
    """
    value = (raw or "").strip()
    if not value:
        return None
    if value.startswith("/") and not value.startswith("//"):
        return value
    try:
        return validate_stored_url(value)
    except UrlValidationError:
        return None
