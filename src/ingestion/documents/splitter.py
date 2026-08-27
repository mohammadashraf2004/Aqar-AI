"""Text splitting for RAG ingestion.

Fixes the legacy ``ProcessController.process_simpler_splitter`` bugs:
  * it appended a trailing empty chunk (``if len(current_chunk) >= 0``);
  * ``overlap_size`` was accepted but never applied;
  * loader metadata (source, page) was discarded.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Chunk:
    text: str
    metadata: dict = field(default_factory=dict)


def split_text(
    text: str,
    *,
    chunk_size: int = 800,
    overlap: int = 120,
    metadata: dict | None = None,
    separator: str = "\n",
) -> list[Chunk]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be > 0")
    if not 0 <= overlap < chunk_size:
        raise ValueError("overlap must be in [0, chunk_size)")
    meta = dict(metadata or {})

    lines = [ln.strip() for ln in text.split(separator) if ln.strip()]
    chunks: list[Chunk] = []
    current = ""
    for line in lines:
        candidate = f"{current}{separator}{line}" if current else line
        if len(candidate) > chunk_size and current:
            chunks.append(Chunk(current.strip(), dict(meta)))
            tail = current[-overlap:] if overlap else ""
            current = f"{tail}{separator}{line}" if tail else line
        else:
            current = candidate
    if current.strip():
        chunks.append(Chunk(current.strip(), dict(meta)))

    for i, c in enumerate(chunks):
        c.metadata.setdefault("chunk_index", i)
    return chunks
