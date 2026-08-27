"""Legacy RAG-namespace DAO. Operates on ``KnowledgeBase`` (was ``projects``).

Kept working for the legacy /api/v1/nlp + /api/v1/data routes until Phase 6
replaces it with ``repositories/knowledge_base_repository.py``.
"""
from sqlalchemy import func
from sqlalchemy.future import select

from .BaseDataModel import BaseDataModel
from .db_schemes import KnowledgeBase


class ProjectModel(BaseDataModel):
    def __init__(self, db_client: object):
        super().__init__(db_client=db_client)
        self.db_client = db_client

    @classmethod
    async def create_instance(cls, db_client: object):
        return cls(db_client)

    async def create_project(self, project: KnowledgeBase):
        async with self.db_client() as session:
            async with session.begin():
                session.add(project)
            await session.commit()
            await session.refresh(project)
        return project

    async def get_project_or_create_one(self, project_id: int):
        async with self.db_client() as session:
            async with session.begin():
                result = await session.execute(
                    select(KnowledgeBase).where(KnowledgeBase.id == project_id)
                )
                kb = result.scalar_one_or_none()
                if kb is not None:
                    return kb
            kb = KnowledgeBase(id=project_id, name=f"kb-{project_id}")
            return await self.create_project(project=kb)

    async def get_all_projects(self, page: int = 1, page_size: int = 10):
        async with self.db_client() as session:
            async with session.begin():
                total = (
                    await session.execute(select(func.count(KnowledgeBase.id)))
                ).scalar_one()
                total_pages = (total + page_size - 1) // page_size
                rows = (
                    await session.execute(
                        select(KnowledgeBase)
                        .offset((page - 1) * page_size)
                        .limit(page_size)
                    )
                ).scalars().all()
                return rows, total_pages
