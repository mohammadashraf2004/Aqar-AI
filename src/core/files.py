"""Upload validation and storage-key safety (security spec §34–38).

Every uploaded byte is untrusted. A declared extension and a declared
``Content-Type`` are both client-controlled, so neither is evidence of anything;
what the file *is* comes from its magic bytes.

Also home to the two path defences:

* :func:`safe_filename` — the name we keep for display/provenance. Strips
  directory components, control characters and Windows reserved names, so
  ``../../etc/passwd`` and ``..\\..\\config`` collapse to a harmless leaf.
* :func:`validate_storage_key` — the key we accept from a URL or a database
  field before touching the local-filesystem backend. Storage keys are minted
  by :meth:`StorageService.make_key` and always match a narrow charset; anything
  else is rejected rather than normalised (§37).

Archives are refused outright: nothing in the product needs one, and accepting
them would pull in zip-bomb, traversal and recursion handling for no gain (§37).
"""
from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass

# ── magic-byte signatures ─────────────────────────────────────────
# (offset, signature) pairs; a file matches if any pair matches.
_SIGNATURES: dict[str, tuple[tuple[int, bytes], ...]] = {
    "image/jpeg": ((0, b"\xff\xd8\xff"),),
    "image/png": ((0, b"\x89PNG\r\n\x1a\n"),),
    "image/webp": ((0, b"RIFF"), (8, b"WEBP")),
    "image/avif": ((4, b"ftypavif"), (4, b"ftypavis"), (4, b"ftypmif1")),
    "application/pdf": ((0, b"%PDF-"),),
    "model/gltf-binary": ((0, b"glTF"),),
    "application/zip": ((0, b"PK\x03\x04"), (0, b"PK\x05\x06"), (0, b"PK\x07\x08")),
}

# Container formats we must never store or process (§37).
_ARCHIVE_SIGNATURES: tuple[bytes, ...] = (
    b"PK\x03\x04",       # zip / jar
    b"\x1f\x8b",         # gzip
    b"BZh",              # bzip2
    b"\xfd7zXZ",         # xz
    b"7z\xbc\xaf\x27\x1c",  # 7-zip
    b"Rar!\x1a\x07",     # rar
)

# OOXML (.xlsx) is a zip container, so it is exempted from the archive check by
# the callers that legitimately accept it — and only there.
XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

_WINDOWS_RESERVED = {
    "con", "prn", "aux", "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._\- ]+")
_STORAGE_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-/]{0,511}$")


class FileValidationError(ValueError):
    def __init__(self, message: str, *, status_code: int = 422) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class FileCheck:
    content_type: str
    extension: str
    size: int


def matches_signature(content: bytes, content_type: str) -> bool:
    sigs = _SIGNATURES.get(content_type)
    if not sigs:
        return True  # no signature on file for this type — caller decides
    return all(content[off : off + len(sig)] == sig for off, sig in sigs)


def sniff_content_type(content: bytes) -> str | None:
    """Best-effort type from magic bytes alone. ``None`` when unrecognised."""
    for ctype, sigs in _SIGNATURES.items():
        if all(content[off : off + len(sig)] == sig for off, sig in sigs):
            return ctype
    return None


def looks_like_archive(content: bytes) -> bool:
    return any(content.startswith(sig) for sig in _ARCHIVE_SIGNATURES)


def safe_filename(raw: str | None, *, fallback: str = "upload", max_length: int = 120) -> str:
    """Reduce a client-supplied filename to a safe display leaf (§34, §37).

    Never used to build a storage path — keys come from ``make_key`` — but the
    value is persisted and shown in the portal, so it must not carry traversal
    sequences, control characters or a reserved device name.
    """
    name = unicodedata.normalize("NFKC", (raw or "").strip())
    name = name.replace("\\", "/").split("/")[-1]  # drop any directory part
    name = "".join(ch for ch in name if ch.isprintable())
    name = _SAFE_NAME.sub("_", name).strip(" .")
    if not name:
        return fallback
    stem, dot, ext = name.rpartition(".")
    if dot and stem.lower() in _WINDOWS_RESERVED:
        stem = f"_{stem}"
        name = f"{stem}.{ext}"
    elif not dot and name.lower() in _WINDOWS_RESERVED:
        name = f"_{name}"
    if len(name) > max_length:
        stem, dot, ext = name.rpartition(".")
        keep = max_length - (len(ext) + 1 if dot else 0)
        name = f"{stem[:keep]}.{ext}" if dot else name[:max_length]
    return name or fallback


def file_extension(filename: str | None) -> str:
    """Lowercase extension without the dot, from a *sanitised* filename."""
    name = safe_filename(filename)
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def validate_upload(
    content: bytes,
    *,
    filename: str | None,
    content_type: str | None,
    allowed: dict[str, str],
    max_mb: int,
    label: str = "file",
    allow_archive: bool = False,
) -> FileCheck:
    """Full untrusted-upload gate: emptiness, size, declared type, extension,
    magic bytes, archive rejection (§34–37).

    ``allowed`` maps accepted content types to their canonical extension.
    """
    if not content:
        raise FileValidationError(f"{label} is empty")
    limit = max_mb * 1024 * 1024
    if len(content) > limit:
        raise FileValidationError(f"{label} exceeds {max_mb} MB", status_code=413)

    declared = (content_type or "").split(";")[0].strip().lower()
    expected_ext = allowed.get(declared)
    if expected_ext is None:
        raise FileValidationError(
            f"unsupported {label} type {declared or 'unknown'!r}; allowed: {sorted(allowed)}"
        )

    if not allow_archive and looks_like_archive(content):
        raise FileValidationError(f"archives are not accepted as a {label}")

    if not matches_signature(content, declared):
        raise FileValidationError(
            f"{label} content does not match its declared type {declared!r}"
        )

    ext = file_extension(filename) or expected_ext
    if ext not in {v for v in allowed.values()} | {expected_ext}:
        raise FileValidationError(f"{label} extension {ext!r} does not match {declared!r}")

    return FileCheck(content_type=declared, extension=expected_ext, size=len(content))


def validate_storage_key(key: str) -> str:
    """Reject anything that is not a key this application minted (§37).

    Guards the local-filesystem storage backend, where a key becomes a path.
    Traversal, absolute paths, backslashes, NUL bytes, URL-encoded dots and
    empty segments are all refused — no normalisation, no second guesses.
    """
    if not key or not _STORAGE_KEY.match(key):
        raise FileValidationError("invalid storage key", status_code=404)
    if ".." in key or key.startswith("/") or "//" in key:
        raise FileValidationError("invalid storage key", status_code=404)
    if any(part in ("", ".", "..") for part in key.split("/")):
        raise FileValidationError("invalid storage key", status_code=404)
    return key


def resolve_within(root: str | os.PathLike, key: str):
    """Resolve ``root/key`` and prove the result is still inside ``root``.

    Belt and braces after :func:`validate_storage_key`: symlinks inside the
    storage directory could otherwise escape it.
    """
    from pathlib import Path

    root_path = Path(root).resolve()
    candidate = (root_path / validate_storage_key(key)).resolve()
    if not candidate.is_relative_to(root_path):
        raise FileValidationError("invalid storage key", status_code=404)
    return candidate
