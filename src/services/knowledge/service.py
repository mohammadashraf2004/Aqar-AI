"""Knowledge retrieval service — the refactored RAG pipeline (report §13, §17).

Used by the RAG agent's ``search_project_knowledge`` tool. Answers ONLY from
retrieved context; when nothing relevant is found it says so (``has_support`` =
False) rather than inventing (report §39).
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.db_schemes.document import Document
from models.db_schemes.knowledge import DataChunk
from schemas.knowledge import (
    Citation,
    KnowledgeAnswer,
    KnowledgeFilters,
    KnowledgeRetrieval,
    RetrievalScope,
)
from services.knowledge.retrieval import HybridRetriever, collection_name


class KnowledgeRetrievalService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        embedding_client,
        generation_client=None,
        vectordb_client,
        template_parser=None,
    ) -> None:
        self.session = session
        self.embedding = embedding_client
        self.generation = generation_client
        self.vectordb = vectordb_client
        self.templates = template_parser
        self.retriever = HybridRetriever(session, embedding_client, vectordb_client)

    @classmethod
    def from_app(cls, app, session: AsyncSession) -> KnowledgeRetrievalService:
        return cls(
            session,
            embedding_client=app.embedding_client,
            generation_client=app.generation_client,
            vectordb_client=app.vectordb_client,
            template_parser=getattr(app, "template_parser", None),
        )

    # ── retrieval ────────────────────────────────────────────────
    async def retrieve(
        self,
        kb_id: int,
        query: str,
        *,
        scope: RetrievalScope,
        filters: KnowledgeFilters | None = None,
        top_k: int = 6,
    ) -> KnowledgeRetrieval:
        """Retrieve within ``scope`` (security spec §28–29).

        ``scope`` is required and comes from the authenticated principal; see
        ``services.knowledge.retrieval`` for why it is never defaulted.
        """
        top_k = max(1, min(int(top_k), 20))
        chunks = await self.retriever.retrieve(
            kb_id, query, scope=scope, filters=filters, top_k=top_k
        )
        from core.observability import RAG_RETRIEVALS

        RAG_RETRIEVALS.labels(has_support=str(bool(chunks)).lower()).inc()
        return KnowledgeRetrieval(query=query, has_support=bool(chunks), chunks=chunks)

    # ── answer ───────────────────────────────────────────────────
    async def answer(
        self,
        kb_id: int,
        query: str,
        *,
        scope: RetrievalScope,
        filters: KnowledgeFilters | None = None,
        top_k: int = 6,
    ) -> KnowledgeAnswer:
        retrieval = await self.retrieve(
            kb_id, query, scope=scope, filters=filters, top_k=top_k
        )
        if not retrieval.has_support:
            return KnowledgeAnswer(
                query=query, answer=None, has_support=False, citations=[], chunks_used=0
            )

        citations = [c.citation for c in retrieval.chunks]
        if self.generation is None or self.templates is None:
            # retrieval-only mode (no LLM configured)
            return KnowledgeAnswer(
                query=query, answer=None, has_support=True,
                citations=citations, chunks_used=len(retrieval.chunks),
            )

        # Retrieved documents are third-party content: fenced as RETRIEVED DATA
        # and explicitly outranked by the system section (§27, §86–87). The
        # answer is screened before it leaves the service (§76).
        from core.ai_guardrails import (
            INSTRUCTION_PRIORITY_NOTICE,
            screen_response,
            wrap_untrusted,
        )

        system_prompt = self.templates.get("rag", "system_prompt")
        docs_prompt = "\n".join(
            wrap_untrusted(
                "RETRIEVED DATA",
                self.templates.get(
                    "rag",
                    "document_prompt",
                    {"doc_num": i + 1, "chunk_text": self.generation.process_text(c.text)},
                ),
            )
            for i, c in enumerate(retrieval.chunks)
        )
        footer = self.templates.get("rag", "footer_prompt", {"query": query})
        chat_history = [
            self.generation.construct_prompt(
                prompt=f"{system_prompt}\n\n{INSTRUCTION_PRIORITY_NOTICE}",
                role=self.generation.enums.SYSTEM.value,
            )
        ]
        answer_text = self.generation.generate_text(
            prompt="\n\n".join([docs_prompt, footer]), chat_history=chat_history
        )
        screened = screen_response(answer_text)
        return KnowledgeAnswer(
            query=query,
            answer=screened.text or None,
            has_support=True,
            citations=citations,
            chunks_used=len(retrieval.chunks),
        )

    # ── indexing ─────────────────────────────────────────────────
    async def index_chunk_rows(self, kb_id: int, chunk_ids: list[int]) -> int:
        """Embed the given ``chunks`` rows and upsert them into the kb's vector
        collection with retrieval metadata attached."""
        if not chunk_ids:
            return 0
        rows = (
            (
                await self.session.execute(
                    select(DataChunk).where(DataChunk.id.in_(chunk_ids))
                )
            )
            .scalars()
            .all()
        )
        if not rows:
            return 0

        doc_ids = {r.document_id for r in rows if r.document_id}
        docs: dict[int, Document] = {}
        if doc_ids:
            docs = {
                d.id: d
                for d in (
                    await self.session.execute(
                        select(Document).where(Document.id.in_(doc_ids))
                    )
                ).scalars()
            }

        coll = collection_name(kb_id, self.embedding.embedding_size)
        await self.vectordb.create_collection(
            collection_name=coll, embedding_size=self.embedding.embedding_size, do_reset=False
        )

        texts = [r.chunk_text for r in rows]
        vectors = self.embedding.embed_text(text=texts, document_type="document")
        metadata = []
        for r in rows:
            doc = docs.get(r.document_id) if r.document_id else None
            md = dict(r.chunk_metadata or {})
            if doc is not None:
                md.setdefault("document_id", doc.id)
                md.setdefault("document_type", doc.document_type.value)
                md.setdefault("source_name", doc.source_name or doc.title)
                if doc.language:
                    md.setdefault("language", doc.language.value)
                if doc.project_id:
                    md.setdefault("project_id", doc.project_id)
                if doc.developer_id:
                    md.setdefault("developer_id", doc.developer_id)
            metadata.append(md)

        await self.vectordb.insert_many(
            collection_name=coll,
            texts=texts,
            vectors=vectors,
            metadata=metadata,
            record_ids=[r.id for r in rows],
        )
        return len(rows)

    @staticmethod
    def _citations(chunks) -> list[Citation]:
        return [c.citation for c in chunks]
