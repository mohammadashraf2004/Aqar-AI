from __future__ import annotations

import datetime as _dt

from core.enums import DocumentStatus, DocumentType, DocumentVisibility, Language
from schemas.common import ORMModel

# Default retrieval scope per document kind (security spec §28).
#
# The rule of thumb: anything a developer would happily hand a walk-in buyer is
# PUBLIC; anything commercially sensitive is TENANT; anything with a
# counterparty's personal or contractual detail in it is PRIVATE. A developer
# can always narrow this at upload time, and the default errs toward the
# narrower option whenever the type is ambiguous.
_DEFAULT_VISIBILITY: dict[DocumentType, DocumentVisibility] = {
    DocumentType.BROCHURE: DocumentVisibility.PUBLIC,
    DocumentType.FAQ: DocumentVisibility.PUBLIC,
    DocumentType.AMENITY: DocumentVisibility.PUBLIC,
    DocumentType.SPEC: DocumentVisibility.PUBLIC,
    DocumentType.DELIVERY: DocumentVisibility.PUBLIC,
    DocumentType.POLICY: DocumentVisibility.PUBLIC,
    DocumentType.MAINTENANCE: DocumentVisibility.PUBLIC,
    DocumentType.PRICE_LIST: DocumentVisibility.TENANT,
    DocumentType.CONTRACT: DocumentVisibility.PRIVATE,
    DocumentType.OTHER: DocumentVisibility.TENANT,
}


def default_visibility(document_type: DocumentType) -> DocumentVisibility:
    return _DEFAULT_VISIBILITY.get(document_type, DocumentVisibility.TENANT)


class DocumentOut(ORMModel):
    id: int
    kb_id: int
    developer_id: int | None
    project_id: int | None
    title: str
    document_type: DocumentType
    visibility: DocumentVisibility
    language: Language | None
    source_name: str | None
    object_key: str | None
    page_count: int | None
    chunk_count: int
    status: DocumentStatus
    error: str | None
    created_at: _dt.datetime
