"""Hybrid retrieval: vector (pgvector) + Postgres FTS + metadata filter,
merged with Reciprocal Rank Fusion (report §14).

Vectors live in per-namespace ``collection_<size>_<kb_id>`` tables (D3); FTS and
metadata live on the stable ``chunks`` table. Both sides key on ``chunk_id``.

**Access control (security spec §28–29).** Every retrieval takes a mandatory
:class:`RetrievalScope` derived from the authenticated principal. It is applied
as a SQL predicate over ``documents`` to the *candidate* set — after both
retrieval arms have produced hits, before ranking, and long before any text is
handed to a model. Two consequences worth stating plainly:

* The vector index is not authorization-aware, and it never has to be. A vector
  hit is only a candidate id; it survives only if the authorization query says
  the caller may see that chunk. Metadata copied into the vector store is used
  for relevance, never for permission.
* A chunk with no ``documents`` row carries no visibility, so it is retrievable
  only by a platform admin. That is the conservative reading, and it keeps
  legacy chunks ingested before the visibility column existed out of tenant and
  public results.

``scope`` is a required argument on purpose. An access-control parameter that
defaults to something is an access-control parameter that will eventually be
forgotten at a call site.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from schemas.knowledge import Citation, KnowledgeChunk, KnowledgeFilters, RetrievalScope


@dataclass
class _Hit:
    chunk_id: int
    vector_rank: int | None = None
    fts_rank: int | None = None


def collection_name(kb_id: int, embedding_size: int) -> str:
    return f"collection_{embedding_size}_{kb_id}".strip()


def _scope_clause(scope: RetrievalScope, params: dict) -> str:
    """SQL predicate over the joined ``documents`` alias ``d`` for ``scope``.

    Returns a clause that is always safe to ``AND`` into a WHERE. Values go in
    through bind parameters — never string interpolation (§18).
    """
    if scope.unrestricted:
        return "TRUE"

    allowed = {v.value for v in scope.visibilities}
    branches: list[str] = []
    if "public" in allowed:
        branches.append("d.visibility = 'public'")
    if "tenant" in allowed and scope.developer_ids:
        params["scope_dev_ids"] = list(scope.developer_ids)
        branches.append("(d.visibility = 'tenant' AND d.developer_id IN :scope_dev_ids)")
    if not branches:
        return "FALSE"
    return "d.id IS NOT NULL AND (" + " OR ".join(branches) + ")"


def _expanding(sql, params: dict):
    """Bind the list-valued parameters this module uses, when present."""
    if "scope_dev_ids" in params:
        sql = sql.bindparams(bindparam("scope_dev_ids", expanding=True))
    return sql


class HybridRetriever:
    def __init__(self, session: AsyncSession, embedding_client, vectordb_client) -> None:
        self.session = session
        self.embedding = embedding_client
        self.vectordb = vectordb_client

    async def retrieve(
        self,
        kb_id: int,
        query: str,
        *,
        scope: RetrievalScope,
        filters: KnowledgeFilters | None = None,
        top_k: int = 6,
    ) -> list[KnowledgeChunk]:
        s = get_settings()
        filters = filters or KnowledgeFilters()
        vec_k, fts_k, rrf_k = s.RETRIEVAL_VECTOR_TOP_K, s.RETRIEVAL_FTS_TOP_K, s.RETRIEVAL_RRF_K

        hits: dict[int, _Hit] = {}

        # ── vector side ──
        vectors = self.embedding.embed_text(text=query, document_type="query")
        qvec = vectors[0] if isinstance(vectors, list) and vectors else None
        if qvec:
            coll = collection_name(kb_id, self.embedding.embedding_size)
            try:
                vres = await self.vectordb.search_by_vector(
                    collection_name=coll, vector=qvec, limit=vec_k
                )
            except Exception:
                vres = None
            min_score = s.RETRIEVAL_MIN_VECTOR_SCORE
            kept = 0
            for doc in vres or []:
                cid = getattr(doc, "chunk_id", None)
                if cid is None or getattr(doc, "score", 0.0) < min_score:
                    continue
                hits.setdefault(cid, _Hit(cid)).vector_rank = kept
                kept += 1

        # ── FTS side (+ metadata filter) ──
        for rank, cid in enumerate(await self._fts(kb_id, query, filters, scope, fts_k)):
            hits.setdefault(cid, _Hit(cid)).fts_rank = rank

        if not hits:
            return []

        # ── authorization gate (§28) ──
        # Applies to the union of both arms, so a vector-only hit can never
        # bypass the scope the FTS query was built with.
        permitted = await self._authorized(list(hits), kb_id, filters, scope)
        hits = {cid: h for cid, h in hits.items() if cid in permitted}
        if not hits:
            return []

        # ── Reciprocal Rank Fusion ──
        def rrf(h: _Hit) -> float:
            score = 0.0
            if h.vector_rank is not None:
                score += 1.0 / (rrf_k + h.vector_rank + 1)
            if h.fts_rank is not None:
                score += 1.0 / (rrf_k + h.fts_rank + 1)
            return score

        ordered = sorted(hits.values(), key=rrf, reverse=True)[:top_k]
        return await self._materialise(ordered, rrf)

    # ── candidate authorization ─────────────────────────────────
    async def _authorized(
        self,
        chunk_ids: list[int],
        kb_id: int,
        filters: KnowledgeFilters,
        scope: RetrievalScope,
    ) -> set[int]:
        """Ids from ``chunk_ids`` this scope may actually see."""
        if not chunk_ids:
            return set()
        params: dict = {"ids": chunk_ids, "kb": kb_id}
        clauses = ["c.id IN :ids", "c.kb_id = :kb", _scope_clause(scope, params)]
        clauses += _filter_clauses(filters, params)
        sql = _expanding(
            text(
                "SELECT c.id FROM chunks c "
                "LEFT JOIN documents d ON d.id = c.document_id "
                f"WHERE {' AND '.join(clauses)}"
            ).bindparams(bindparam("ids", expanding=True)),
            params,
        )
        rows = (await self.session.execute(sql, params)).scalars().all()
        return set(rows)

    async def _fts(
        self,
        kb_id: int,
        query: str,
        filters: KnowledgeFilters,
        scope: RetrievalScope,
        limit: int,
    ) -> list[int]:
        params: dict = {"kb": kb_id, "q": query, "lim": limit}
        clauses = [
            "c.kb_id = :kb",
            "c.search_vector @@ websearch_to_tsquery('simple', :q)",
            _scope_clause(scope, params),
        ]
        clauses += _filter_clauses(filters, params)

        sql = _expanding(
            text(
                "SELECT c.id FROM chunks c "
                "LEFT JOIN documents d ON d.id = c.document_id "
                f"WHERE {' AND '.join(clauses)} "
                "ORDER BY ts_rank(c.search_vector, websearch_to_tsquery('simple', :q)) DESC "
                "LIMIT :lim"
            ),
            params,
        )
        rows = (await self.session.execute(sql, params)).scalars().all()
        return list(rows)

    async def _materialise(self, ordered: list[_Hit], rrf) -> list[KnowledgeChunk]:
        ids = [h.chunk_id for h in ordered]
        sql = text(
            """
            SELECT c.id, c.chunk_text, c.chunk_metadata,
                   d.id AS doc_id, d.title AS doc_title, d.source_name AS doc_source,
                   d.project_id AS doc_project, d.developer_id AS doc_developer
            FROM chunks c
            LEFT JOIN documents d ON d.id = c.document_id
            WHERE c.id IN :ids
            """
        ).bindparams(bindparam("ids", expanding=True))
        rows = {r.id: r for r in (await self.session.execute(sql, {"ids": ids})).all()}

        out: list[KnowledgeChunk] = []
        for h in ordered:
            r = rows.get(h.chunk_id)
            if r is None:
                continue
            meta = r.chunk_metadata or {}
            out.append(
                KnowledgeChunk(
                    text=r.chunk_text,
                    score=round(rrf(h), 6),
                    vector_rank=h.vector_rank,
                    fts_rank=h.fts_rank,
                    citation=Citation(
                        chunk_id=h.chunk_id,
                        document_id=r.doc_id,
                        document_title=r.doc_title or meta.get("source_name"),
                        source_name=r.doc_source or meta.get("source_name"),
                        project_id=r.doc_project or _as_int(meta.get("project_id")),
                        developer_id=r.doc_developer or _as_int(meta.get("developer_id")),
                        page=_as_int(meta.get("page")),
                    ),
                )
            )
        return out


def _filter_clauses(filters: KnowledgeFilters, params: dict) -> list[str]:
    """Caller-supplied narrowing, always ANDed on top of the scope clause."""
    clauses: list[str] = []
    if filters.document_type is not None:
        clauses.append("c.chunk_metadata->>'document_type' = :dt")
        params["dt"] = filters.document_type.value
    if filters.language is not None:
        clauses.append("c.chunk_metadata->>'language' = :lang")
        params["lang"] = filters.language.value
    if filters.project_id is not None:
        clauses.append("c.chunk_metadata->>'project_id' = :pid")
        params["pid"] = str(filters.project_id)
    if filters.developer_id is not None:
        clauses.append("c.chunk_metadata->>'developer_id' = :did")
        params["did"] = str(filters.developer_id)
    return clauses


def _as_int(v) -> int | None:
    try:
        return int(v) if v is not None else None
    except (TypeError, ValueError):
        return None
