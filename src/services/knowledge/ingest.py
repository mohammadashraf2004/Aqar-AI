"""Document ingestion (spec §12): upload → object storage → parse → chunk →
embed → pgvector. The raw file lives in object storage; only text/vectors land
in Postgres. 3D assets never pass through here."""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.enums import (
    AssetType,
    DocumentStatus,
    DocumentType,
    DocumentVisibility,
    Language,
)
from core.files import FileValidationError, file_extension, safe_filename, validate_upload
from core.logging import get_logger
from ingestion.documents.extract import extract_text
from ingestion.documents.splitter import split_text
from models.db_schemes.document import Document
from models.db_schemes.knowledge import Asset, DataChunk
from repositories.knowledge_base_repository import (
    DataChunkRepository,
    DocumentRepository,
    KnowledgeBaseRepository,
)
from schemas.document import default_visibility
from services.knowledge.service import KnowledgeRetrievalService
from storage.service import get_storage

log = get_logger("ingest")

# Content types accepted for RAG ingestion, mapped to their canonical
# extension. Anything not on this list is refused outright — including every
# archive format (§37) and macro-enabled spreadsheets (§84).
XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
ALLOWED_DOCUMENT_TYPES: dict[str, str] = {
    "text/plain": "txt",
    "text/markdown": "md",
    "text/csv": "csv",
    "application/pdf": "pdf",
    XLSX_CONTENT_TYPE: "xlsx",
}


class IngestError(Exception):
    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class DocumentIngestionService:
    def __init__(
        self, session: AsyncSession, *, embedding_client, vectordb_client
    ) -> None:
        self.session = session
        self.kbs = KnowledgeBaseRepository(session)
        self.docs = DocumentRepository(session)
        self.chunks = DataChunkRepository(session)
        self.knowledge = KnowledgeRetrievalService(
            session, embedding_client=embedding_client, vectordb_client=vectordb_client
        )
        self.storage = get_storage()

    async def ingest(
        self,
        *,
        developer_id: int,
        project_id: int | None,
        title: str,
        document_type: DocumentType,
        language: Language | None,
        content: bytes,
        filename: str,
        content_type: str | None = None,
        visibility: DocumentVisibility | None = None,
        chunk_size: int = 800,
        overlap: int = 120,
    ) -> Document:
        # Untrusted upload: type, size, extension and magic bytes all checked
        # before a byte is written or parsed (security spec §34–37).
        filename = safe_filename(filename, fallback="document.txt")
        title = (title or filename)[:400]
        try:
            check = validate_upload(
                content,
                filename=filename,
                content_type=content_type,
                allowed=ALLOWED_DOCUMENT_TYPES,
                max_mb=get_settings().DOC_MAX_MB,
                label="document",
                # .xlsx is a zip container, so the archive guard is relaxed only
                # for the spreadsheet type and nothing else.
                allow_archive=(content_type or "").split(";")[0].strip().lower()
                == XLSX_CONTENT_TYPE,
            )
        except FileValidationError as exc:
            raise IngestError(str(exc), status_code=exc.status_code) from exc

        kb = await self.kbs.get_or_create(developer_id=developer_id, project_id=project_id)

        visibility = visibility or default_visibility(document_type)
        ext = file_extension(filename) or check.extension
        key = self.storage.make_key("documents", developer_id, project_id, ext=ext)
        self.storage.put_bytes(key, content, check.content_type)

        doc = Document(
            kb_id=kb.id,
            developer_id=developer_id,
            project_id=project_id,
            title=title,
            document_type=document_type,
            visibility=visibility,
            language=language,
            object_key=key,
            source_name=filename,
            status=DocumentStatus.PROCESSING,
        )
        self.session.add(doc)
        await self.session.flush()

        asset = Asset(
            kb_id=kb.id, asset_type=AssetType.FILE.value, asset_name=filename,
            asset_size=len(content),
        )
        self.session.add(asset)
        await self.session.flush()

        try:
            pages = extract_text(content, filename, content_type)
            chunk_rows: list[DataChunk] = []
            order = 0
            for page_no, page_text in pages:
                for ch in split_text(
                    page_text, chunk_size=chunk_size, overlap=overlap,
                    metadata={
                        "page": page_no,
                        "source_name": filename,
                        "document_type": document_type.value,
                        "visibility": visibility.value,
                        "language": (language.value if language else None),
                        "developer_id": developer_id,
                        "project_id": project_id,
                    },
                ):
                    chunk_rows.append(
                        DataChunk(
                            chunk_text=ch.text,
                            chunk_metadata={k: v for k, v in ch.metadata.items() if v is not None},
                            chunk_order=order,
                            kb_id=kb.id,
                            asset_id=asset.id,
                            document_id=doc.id,
                        )
                    )
                    order += 1

            if not chunk_rows:
                raise IngestError("no extractable text in document", status_code=422)

            self.session.add_all(chunk_rows)
            doc.chunk_count = len(chunk_rows)
            doc.page_count = len(pages)
            # Commit the rows FIRST: the vector-store provider opens its own
            # connections and must see committed ``chunks`` (FK target).
            await self.session.commit()

            chunk_ids = [c.id for c in chunk_rows]
            await self.knowledge.index_chunk_rows(kb.id, chunk_ids)

            doc.status = DocumentStatus.INDEXED
            await self.session.commit()
            from core.observability import INGEST_DOCS
            INGEST_DOCS.labels(status="indexed").inc()
            await self.session.refresh(doc)
            log.info("ingest.indexed", document_id=doc.id, chunks=len(chunk_rows))
            return doc
        except IngestError:
            doc.status = DocumentStatus.FAILED
            await self.session.commit()
            raise
        except Exception as exc:  # noqa: BLE001
            doc.status = DocumentStatus.FAILED
            doc.error = str(exc)[:1000]
            await self.session.commit()
            log.warning("ingest.failed", document_id=doc.id, error=str(exc))
            raise IngestError(f"ingestion failed: {exc}", status_code=500) from exc

    async def delete(self, document_id: int) -> None:
        doc = await self.docs.get(document_id)
        if doc is None:
            return
        chunk_ids = await self.chunks.ids_for_document(document_id)
        # drop vector rows for this document from the kb collection
        try:
            coll = f"collection_{self.knowledge.embedding.embedding_size}_{doc.kb_id}"
            for cid in chunk_ids:
                await self._delete_vector_row(coll, cid)
        except Exception:  # noqa: BLE001
            pass
        if doc.object_key:
            self.storage.delete(doc.object_key)
        await self.session.delete(doc)  # chunks cascade
        await self.session.commit()

    async def _delete_vector_row(self, collection: str, chunk_id: int) -> None:
        from sqlalchemy import text

        await self.session.execute(
            text(f'DELETE FROM "{collection}" WHERE chunk_id = :cid'), {"cid": chunk_id}
        )
