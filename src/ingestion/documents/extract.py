"""Extract plain text (with page markers where available) from an uploaded doc."""
from __future__ import annotations

import io


def extract_text(content: bytes, filename: str, content_type: str | None = None) -> list[tuple[int, str]]:
    """Return ``[(page_number, text), ...]``. page_number is 1-based; 1 for
    formats without pages."""
    name = (filename or "").lower()
    if name.endswith(".pdf") or (content_type or "").endswith("pdf"):
        return _pdf(content)
    if name.endswith((".txt", ".md", ".csv")) or (content_type or "").startswith("text/"):
        return [(1, content.decode("utf-8", errors="replace"))]
    # last resort — try utf-8
    return [(1, content.decode("utf-8", errors="replace"))]


def _pdf(content: bytes) -> list[tuple[int, str]]:
    import fitz  # PyMuPDF

    out: list[tuple[int, str]] = []
    with fitz.open(stream=io.BytesIO(content), filetype="pdf") as doc:
        for i, page in enumerate(doc, start=1):
            text = page.get_text("text").strip()
            if text:
                out.append((i, text))
    return out or [(1, "")]
