from __future__ import annotations

from pydantic import BaseModel, Field

from core.enums import DocumentType, Language


class KnowledgeFilters(BaseModel):
    developer_id: int | None = None
    project_id: int | None = None
    document_type: DocumentType | None = None
    language: Language | None = None


class Citation(BaseModel):
    chunk_id: int
    document_id: int | None = None
    document_title: str | None = None
    source_name: str | None = None
    project_id: int | None = None
    developer_id: int | None = None
    page: int | None = None


class KnowledgeChunk(BaseModel):
    text: str
    score: float
    citation: Citation
    vector_rank: int | None = None
    fts_rank: int | None = None


class KnowledgeRetrieval(BaseModel):
    query: str
    has_support: bool
    chunks: list[KnowledgeChunk]


class KnowledgeAnswerRequest(BaseModel):
    query: str = Field(min_length=2)
    filters: KnowledgeFilters = Field(default_factory=KnowledgeFilters)
    top_k: int = Field(default=6, ge=1, le=20)


class KnowledgeAnswer(BaseModel):
    query: str
    answer: str | None
    has_support: bool
    citations: list[Citation]
    chunks_used: int
