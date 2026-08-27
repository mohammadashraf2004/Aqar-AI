from __future__ import annotations

from sqlalchemy import select

from models.db_schemes.document import Document
from models.db_schemes.knowledge import Asset, DataChunk, KnowledgeBase
from repositories.base import BaseRepository


class KnowledgeBaseRepository(BaseRepository[KnowledgeBase]):
    model = KnowledgeBase

    async def get_or_create(
        self, *, developer_id: int, project_id: int | None = None
    ) -> KnowledgeBase:
        stmt = select(KnowledgeBase).where(KnowledgeBase.developer_id == developer_id)
        stmt = stmt.where(
            KnowledgeBase.project_id == project_id
            if project_id is not None
            else KnowledgeBase.project_id.is_(None)
        )
        kb = (await self.session.execute(stmt)).scalar_one_or_none()
        if kb is None:
            kb = KnowledgeBase(
                developer_id=developer_id,
                project_id=project_id,
                name=f"dev{developer_id}" + (f"-proj{project_id}" if project_id else ""),
            )
            await self.add(kb)
        return kb

    async def for_project(self, project_id: int) -> KnowledgeBase | None:
        return await self.get_by(project_id=project_id)


class DocumentRepository(BaseRepository[Document]):
    model = Document

    async def for_kb(self, kb_id: int) -> list[Document]:
        return list(await self.list(kb_id=kb_id, limit=500, order_by=Document.created_at.desc()))

    async def delete_with_chunks(self, document_id: int) -> None:
        # chunks cascade via FK ondelete; belt-and-braces for the vector rows is
        # the caller's job (drop by chunk_id from the collection).
        doc = await self.get(document_id)
        if doc is not None:
            await self.session.delete(doc)


class DataChunkRepository(BaseRepository[DataChunk]):
    model = DataChunk

    async def ids_for_document(self, document_id: int) -> list[int]:
        rows = await self.session.execute(
            select(DataChunk.id).where(DataChunk.document_id == document_id)
        )
        return list(rows.scalars().all())


class AssetRepository(BaseRepository[Asset]):
    model = Asset
