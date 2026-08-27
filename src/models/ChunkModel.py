"""Legacy chunk DAO. Superseded in Phase 6 by repositories/."""
from sqlalchemy import delete, func
from sqlalchemy.future import select

from .BaseDataModel import BaseDataModel
from .db_schemes import DataChunk


class ChunkModel(BaseDataModel):
    def __init__(self, db_client: object):
        super().__init__(db_client=db_client)
        self.db_client = db_client

    @classmethod
    async def create_instance(cls, db_client: object):
        return cls(db_client)

    async def create_chunk(self, chunk: DataChunk):
        async with self.db_client() as session:
            async with session.begin():
                session.add(chunk)
            await session.commit()
            await session.refresh(chunk)
        return chunk

    async def get_chunk(self, chunk_id: int):
        async with self.db_client() as session:
            result = await session.execute(
                select(DataChunk).where(DataChunk.id == chunk_id)
            )
            return result.scalar_one_or_none()

    async def insert_many_chunks(self, chunks: list, batch_size: int = 100):
        async with self.db_client() as session:
            async with session.begin():
                for i in range(0, len(chunks), batch_size):
                    session.add_all(chunks[i : i + batch_size])
            await session.commit()
        return len(chunks)

    async def delete_chunks_by_project_id(self, project_id: int):
        async with self.db_client() as session:
            result = await session.execute(
                delete(DataChunk).where(DataChunk.kb_id == project_id)
            )
            await session.commit()
        return result.rowcount

    async def get_poject_chunks(self, project_id: int, page_no: int = 1, page_size: int = 50):
        async with self.db_client() as session:
            result = await session.execute(
                select(DataChunk)
                .where(DataChunk.kb_id == project_id)
                .offset((page_no - 1) * page_size)
                .limit(page_size)
            )
            return result.scalars().all()

    async def get_total_chunks_count(self, project_id: int):
        async with self.db_client() as session:
            result = await session.execute(
                select(func.count(DataChunk.id)).where(DataChunk.kb_id == project_id)
            )
            return result.scalar()
