"""Untrusted file handling (security spec §34–38, §84, §93).

The §93 checklist, plus the two path defences. Every case here is a file a
client could send today: a wrong MIME type, a renamed payload, a traversal
filename, a zip bomb, a macro workbook, a corrupt model.
"""
from __future__ import annotations

import io
import zlib

import pytest

pytestmark = [pytest.mark.db, pytest.mark.anyio]

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
GLB = b"glTF" + b"\x02\x00\x00\x00" + b"\x00" * 64
SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def zip_bomb(size_mb: int = 60) -> bytes:
    """A small archive that expands enormously — the §37 decompression case."""
    payload = zlib.compress(b"\x00" * (size_mb * 1024 * 1024), 9)
    # Minimal local file header so it sniffs as a zip.
    return b"PK\x03\x04" + payload


# ── filename sanitisation (§34, §37) ──────────────────────────────
@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("../../../../etc/passwd", "passwd"),
        ("..\\..\\windows\\system32\\config\\sam", "sam"),
        ("/absolute/path/brochure.pdf", "brochure.pdf"),
        ("normal name.pdf", "normal name.pdf"),
        ("", "upload"),
        ("...", "upload"),
        ("shell;rm -rf.txt", "shell_rm -rf.txt"),
        ("con.txt", "_con.txt"),
        ("bad\x00name.txt", "badname.txt"),
    ],
)
def test_safe_filename_collapses_to_a_harmless_leaf(raw, expected):
    from core.files import safe_filename

    assert safe_filename(raw) == expected


@pytest.mark.unit
def test_safe_filename_bounds_length():
    from core.files import safe_filename

    name = safe_filename("a" * 500 + ".pdf")
    assert len(name) <= 120
    assert name.endswith(".pdf")


# ── storage keys (§37) ────────────────────────────────────────────
@pytest.mark.unit
@pytest.mark.parametrize(
    "key",
    [
        "../.env",
        "documents/../../../.env",
        "/etc/passwd",
        "documents//x",
        "documents/./x",
        "..",
        "",
        "C:\\windows\\system32",
        "documents/x\x00.pdf",
    ],
)
def test_traversal_storage_keys_are_rejected(key):
    from core.files import FileValidationError, validate_storage_key

    with pytest.raises(FileValidationError):
        validate_storage_key(key)


@pytest.mark.unit
def test_minted_storage_keys_are_accepted():
    from core.files import validate_storage_key
    from storage.service import StorageService

    key = StorageService.make_key("documents", 1, 2, ext="pdf")
    assert validate_storage_key(key) == key


@pytest.mark.unit
def test_resolve_within_refuses_to_escape_the_root(tmp_path):
    from core.files import FileValidationError, resolve_within

    assert resolve_within(tmp_path, "documents/a.pdf").is_relative_to(tmp_path.resolve())
    with pytest.raises(FileValidationError):
        resolve_within(tmp_path, "../outside.pdf")


async def test_local_storage_route_refuses_traversal(api):
    """The one place a URL segment becomes a filesystem path (§37)."""
    for key in ("../../.env", "..%2f..%2f.env", "/etc/passwd"):
        r = await api.get(f"/api/v1/_local-storage/{key}")
        assert r.status_code == 404, key


# ── magic bytes (§34) ─────────────────────────────────────────────
@pytest.mark.unit
def test_declared_type_must_match_the_bytes():
    from core.files import FileValidationError, validate_upload

    allowed = {"image/png": "png", "image/jpeg": "jpg"}

    ok = validate_upload(PNG, filename="a.png", content_type="image/png", allowed=allowed, max_mb=5)
    assert ok.extension == "png"

    # A JPEG announced as a PNG is refused: the signature is the evidence.
    with pytest.raises(FileValidationError, match="does not match"):
        validate_upload(JPEG, filename="a.png", content_type="image/png", allowed=allowed, max_mb=5)

    # An SVG renamed to .png is refused for the same reason — and SVG is not on
    # the allowlist at all, because it can carry script (§42).
    with pytest.raises(FileValidationError):
        validate_upload(SVG, filename="a.png", content_type="image/png", allowed=allowed, max_mb=5)
    with pytest.raises(FileValidationError, match="unsupported"):
        validate_upload(
            SVG, filename="a.svg", content_type="image/svg+xml", allowed=allowed, max_mb=5
        )


@pytest.mark.unit
def test_size_and_emptiness_are_enforced():
    from core.files import FileValidationError, validate_upload

    allowed = {"image/png": "png"}
    with pytest.raises(FileValidationError) as empty:
        validate_upload(b"", filename="a.png", content_type="image/png", allowed=allowed, max_mb=5)
    assert empty.value.status_code == 422

    big = PNG + b"\x00" * (2 * 1024 * 1024)
    with pytest.raises(FileValidationError) as oversize:
        validate_upload(big, filename="a.png", content_type="image/png", allowed=allowed, max_mb=1)
    assert oversize.value.status_code == 413


@pytest.mark.unit
def test_archives_are_refused_by_default():
    from core.files import FileValidationError, looks_like_archive, validate_upload

    assert looks_like_archive(zip_bomb())
    assert looks_like_archive(b"\x1f\x8b\x08")  # gzip
    assert not looks_like_archive(PNG)

    with pytest.raises(FileValidationError, match="archives"):
        validate_upload(
            zip_bomb(), filename="x.pdf", content_type="application/pdf",
            allowed={"application/pdf": "pdf"}, max_mb=100,
        )


# ── image uploads over HTTP (§34) ─────────────────────────────────
async def test_image_upload_rejects_wrong_type_and_renamed_payload(api, developer_ctx):
    ctx = developer_ctx
    pr = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"], json={"name": "Gallery", "city": "New Cairo"},
    )
    pid = pr.json()["id"]
    url = f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/images"

    ok = await api.post(
        url, headers=ctx["headers"], files={"file": ("a.png", io.BytesIO(PNG), "image/png")}
    )
    assert ok.status_code == 201, ok.text

    # Not an image type at all.
    r = await api.post(
        url, headers=ctx["headers"],
        files={"file": ("a.svg", io.BytesIO(SVG), "image/svg+xml")},
    )
    assert r.status_code == 422

    # Announced as PNG, is not.
    r = await api.post(
        url, headers=ctx["headers"], files={"file": ("a.png", io.BytesIO(SVG), "image/png")}
    )
    assert r.status_code == 422

    # A traversal filename does not become a path — the key is minted, and the
    # upload simply succeeds under a safe key.
    r = await api.post(
        url, headers=ctx["headers"],
        files={"file": ("../../evil.png", io.BytesIO(PNG), "image/png")},
    )
    assert r.status_code == 201
    for key in r.json():
        assert ".." not in key
        assert key.startswith("images/projects/")


# ── 3D uploads (§38) ──────────────────────────────────────────────
async def test_3d_upload_validates_format_magic_bytes_and_archives(api, developer_ctx):
    ctx = developer_ctx
    pr = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"], json={"name": "Viz", "city": "New Cairo"},
    )
    pid = pr.json()["id"]
    ur = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json={"unit_number": "V-1", "property_type": "apartment", "area": "150",
              "bedrooms": 3, "price": "8000000", "status": "available"},
    )
    uid = ur.json()["id"]
    url = (
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}"
        f"/units/{uid}/visualization/model"
    )

    ok = await api.post(
        url, headers=ctx["headers"],
        files={"file": ("m.glb", io.BytesIO(GLB), "model/gltf-binary")},
    )
    assert ok.status_code == 201, ok.text
    assert ok.json()["has_3d"] is True

    # Wrong extension.
    r = await api.post(
        url, headers=ctx["headers"], files={"file": ("m.obj", io.BytesIO(GLB), "text/plain")}
    )
    assert r.status_code == 422

    # Right extension, wrong bytes.
    r = await api.post(
        url, headers=ctx["headers"],
        files={"file": ("m.glb", io.BytesIO(b"not a model at all"), "model/gltf-binary")},
    )
    assert r.status_code == 422

    # A zip renamed to .glb.
    r = await api.post(
        url, headers=ctx["headers"],
        files={"file": ("m.glb", io.BytesIO(zip_bomb(1)), "model/gltf-binary")},
    )
    assert r.status_code == 422


@pytest.mark.unit
def test_gltf_external_references_are_restricted():
    """A .gltf is JSON that can point at other resources (§38)."""
    import json

    from core.files import FileValidationError
    from services.inventory.visualization import _validate_gltf_json

    def doc(uri):
        return json.dumps({"asset": {"version": "2.0"}, "buffers": [{"uri": uri}]}).encode()

    _validate_gltf_json(doc("buffer.bin"))
    _validate_gltf_json(doc("data:application/octet-stream;base64,AAA="))
    _validate_gltf_json(doc("https://cdn.example.com/buffer.bin"))

    for hostile in (
        "file:///etc/passwd",
        "http://169.254.169.254/latest/meta-data/",
        "../../../etc/passwd",
        "/etc/passwd",
    ):
        with pytest.raises(FileValidationError):
            _validate_gltf_json(doc(hostile))

    with pytest.raises(FileValidationError):
        _validate_gltf_json(b"{not json")
    with pytest.raises(FileValidationError):
        _validate_gltf_json(b'{"no": "asset block"}')


# ── document ingestion (§34–37) ───────────────────────────────────
async def test_document_upload_rejects_unsupported_and_archive_payloads(api_kb, developer_ctx_kb):
    ctx = developer_ctx_kb
    pr = await api_kb.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"], json={"name": "Docs", "city": "New Cairo"},
    )
    pid = pr.json()["id"]
    url = f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/documents"

    ok = await api_kb.post(
        url, headers=ctx["headers"],
        files={"file": ("b.txt", io.BytesIO(b"Pool and gym."), "text/plain")},
        data={"document_type": "brochure"},
    )
    assert ok.status_code == 201, ok.text

    # An executable is not a document.
    r = await api_kb.post(
        url, headers=ctx["headers"],
        files={"file": ("x.exe", io.BytesIO(b"MZ\x90\x00"), "application/x-msdownload")},
        data={"document_type": "other"},
    )
    assert r.status_code == 422

    # A zip announced as a PDF.
    r = await api_kb.post(
        url, headers=ctx["headers"],
        files={"file": ("x.pdf", io.BytesIO(zip_bomb(1)), "application/pdf")},
        data={"document_type": "other"},
    )
    assert r.status_code == 422

    # A text file claiming to be a PDF.
    r = await api_kb.post(
        url, headers=ctx["headers"],
        files={"file": ("x.pdf", io.BytesIO(b"just text"), "application/pdf")},
        data={"document_type": "other"},
    )
    assert r.status_code == 422


# ── spreadsheet import (§84) ──────────────────────────────────────
@pytest.mark.unit
def test_macro_workbooks_and_legacy_formats_are_refused():
    from ingestion.excel_csv.units import SheetParseError, read_table

    for name in ("book.xlsm", "book.xltm", "book.xls", "book.xlsb"):
        with pytest.raises(SheetParseError, match="macro-enabled|legacy"):
            read_table(b"PK\x03\x04whatever", name)


@pytest.mark.unit
def test_oversized_and_empty_sheets_are_refused():
    from core.config import get_settings
    from ingestion.excel_csv.units import SheetParseError, read_table

    with pytest.raises(SheetParseError, match="empty"):
        read_table(b"", "units.csv")

    too_big = b"a," * ((get_settings().IMPORT_MAX_MB * 1024 * 1024) // 2 + 10)
    with pytest.raises(SheetParseError, match="exceeds"):
        read_table(too_big, "units.csv")


@pytest.mark.unit
def test_row_and_column_caps_apply():
    from core.config import get_settings
    from ingestion.excel_csv.units import SheetParseError, read_table

    settings = get_settings()
    previous_rows, previous_cols = settings.IMPORT_MAX_ROWS, settings.IMPORT_MAX_COLUMNS
    settings.IMPORT_MAX_ROWS, settings.IMPORT_MAX_COLUMNS = 5, 4
    try:
        rows = "unit_number,price\n" + "".join(f"A-{i},1000\n" for i in range(20))
        with pytest.raises(SheetParseError, match="rows"):
            read_table(rows.encode(), "units.csv")

        wide = ",".join(f"c{i}" for i in range(10)) + "\n" + ",".join("1" for _ in range(10)) + "\n"
        with pytest.raises(SheetParseError, match="columns"):
            read_table(wide.encode(), "units.csv")
    finally:
        settings.IMPORT_MAX_ROWS, settings.IMPORT_MAX_COLUMNS = previous_rows, previous_cols


@pytest.mark.unit
def test_parser_errors_do_not_leak_library_internals():
    """§59: a malformed upload must not return a stack of library detail."""
    from ingestion.excel_csv.units import SheetParseError, read_table

    with pytest.raises(SheetParseError) as exc:
        read_table(b"\x00\x01\x02 not a spreadsheet", "units.xlsx")
    message = str(exc.value)
    assert "openpyxl" not in message
    assert "Traceback" not in message
    assert "\\" not in message  # no Windows paths


# ── CSV injection (§83) ───────────────────────────────────────────
@pytest.mark.unit
@pytest.mark.parametrize(
    "value",
    ["=cmd|'/c calc'!A0", "+1+1", "-1+1", "@SUM(A1)", "\tstart", "\rstart"],
)
def test_formula_cells_are_neutralised(value):
    from core.csv_safe import escape_cell

    assert escape_cell(value).startswith("'")


@pytest.mark.unit
def test_ordinary_values_are_untouched_and_rows_round_trip():
    import csv as _csv

    from core.csv_safe import escape_cell, write_csv

    assert escape_cell("Taj City") == "Taj City"
    assert escape_cell(8_000_000) == "8000000"
    assert escape_cell(None) == ""

    out = write_csv(
        [{"name": "=HYPERLINK(\"http://evil\")", "price": 100, "extra": "dropped"}],
        columns=["name", "price"],
    )
    rows = list(_csv.reader(io.StringIO(out)))
    assert rows[0] == ["name", "price"]
    assert rows[1][0].startswith("'=")
    # Only declared columns are emitted — an export cannot widen by accident.
    assert "dropped" not in out
