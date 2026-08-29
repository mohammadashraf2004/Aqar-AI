from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field

from core.enums import DocumentType, DocumentVisibility, Language


class KnowledgeFilters(BaseModel):
    """Caller-supplied *narrowing* only.

    Every field here can only make a retrieval more specific. Widening is
    impossible by construction: the authorization boundary is
    :class:`RetrievalScope`, which is derived from the authenticated principal
    and intersected with these filters in the SQL (security spec §28–29). A
    client passing ``developer_id`` of somebody else's tenant narrows to the
    empty set — it does not reach their documents.
    """

    model_config = ConfigDict(extra="forbid")

    developer_id: int | None = None
    project_id: int | None = None
    document_type: DocumentType | None = None
    language: Language | None = None


@dataclass(frozen=True)
class RetrievalScope:
    """What a given principal is allowed to retrieve (§28–29).

    Constructed from the authenticated identity — never from request input —
    and applied in the retrieval SQL *before* results are returned, so an
    unauthorized chunk never reaches the model at all.
    """

    visibilities: frozenset[DocumentVisibility]
    developer_ids: frozenset[int] = frozenset()
    unrestricted: bool = False

    @classmethod
    def public(cls) -> RetrievalScope:
        """Anonymous and ordinary signed-in users: public documents only."""
        return cls(visibilities=frozenset({DocumentVisibility.PUBLIC}))

    @classmethod
    def for_developers(cls, developer_ids) -> RetrievalScope:
        """Developer staff: public documents plus their own tenant documents."""
        ids = frozenset(int(d) for d in developer_ids)
        if not ids:
            return cls.public()
        return cls(
            visibilities=frozenset(
                {DocumentVisibility.PUBLIC, DocumentVisibility.TENANT}
            ),
            developer_ids=ids,
        )

    @classmethod
    def platform_admin(cls) -> RetrievalScope:
        return cls(visibilities=frozenset(DocumentVisibility), unrestricted=True)

    @classmethod
    def for_principal(cls, principal) -> RetrievalScope:
        if principal is None:
            return cls.public()
        if getattr(principal, "is_platform_admin", False):
            return cls.platform_admin()
        return cls.for_developers(getattr(principal, "developer_ids", ()) or ())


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
