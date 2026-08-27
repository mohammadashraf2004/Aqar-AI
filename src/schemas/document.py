from __future__ import annotations

import datetime as _dt

from core.enums import DocumentStatus, DocumentType, Language
from schemas.common import ORMModel


class DocumentOut(ORMModel):
    id: int
    kb_id: int
    developer_id: int | None
    project_id: int | None
    title: str
    document_type: DocumentType
    language: Language | None
    source_name: str | None
    object_key: str | None
    page_count: int | None
    chunk_count: int
    status: DocumentStatus
    error: str | None
    created_at: _dt.datetime
