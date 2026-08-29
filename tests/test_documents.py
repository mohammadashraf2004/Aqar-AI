from __future__ import annotations

import io

import pytest

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


BROCHURE = (
    "Taj City is a compound in New Cairo by City Edge Developments.\n"
    "Amenities include a swimming pool, a central lagoon, a gym, a clubhouse and 24/7 security.\n"
    "Units are delivered fully finished with central air conditioning.\n"
    "The maintenance fee is 8 percent of the unit price and is paid on delivery.\n"
    "Phase one delivery is scheduled for the fourth quarter of 2027.\n"
)


async def _project(api, ctx) -> int:
    r = await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects",
        headers=ctx["headers"],
        json={"name": "Taj City", "city": "New Cairo"},
    )
    return r.json()["id"]


async def _upload(api, ctx, pid, text=BROCHURE, name="brochure.txt", dtype="brochure"):
    files = {"file": (name, io.BytesIO(text.encode()), "text/plain")}
    return await api.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/documents"
        f"?_={name}",
        headers=ctx["headers"],
        files=files,
        data={"document_type": dtype, "title": "Taj City Brochure", "language": "en"},
    )


async def test_ingest_indexes_and_is_searchable(api_kb, developer_ctx_kb):
    ctx = developer_ctx_kb
    pid = await _project(api_kb, ctx)

    r = await _upload(api_kb, ctx, pid)
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["status"] == "indexed"
    assert doc["chunk_count"] >= 1
    assert doc["object_key"].startswith("documents/")

    r = await api_kb.get(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/documents",
        headers=ctx["headers"],
    )
    assert len(r.json()) == 1

    # searchable via the knowledge subsystem
    from tests._fakes import FakeEmbedding, FakeGeneration

    from services.knowledge.service import KnowledgeRetrievalService
    from stores.vectordb.providers.PGVectorProvider import PGVectorProvider

    sm = api_kb._sessionmaker
    async with sm() as s:
        from repositories.knowledge_base_repository import KnowledgeBaseRepository

        kb = await KnowledgeBaseRepository(s).for_project(pid)
        svc = KnowledgeRetrievalService(
            s, embedding_client=FakeEmbedding(), generation_client=FakeGeneration(),
            vectordb_client=PGVectorProvider(
                db_client=sm, default_vector_size=FakeEmbedding.embedding_size,
                distance_method="cosine", index_threshold=10_000,
            ),
        )
        from schemas.knowledge import RetrievalScope

        # A brochure defaults to PUBLIC visibility, so the anonymous scope
        # reaches it — that is what makes it usable from /chat (§28).
        res = await svc.retrieve(
            kb.id, "swimming pool lagoon gym", scope=RetrievalScope.public()
        )
        assert res.has_support
        assert any("pool" in c.text.lower() for c in res.chunks)
        assert res.chunks[0].citation.document_title == "Taj City Brochure"


async def test_rag_agent_answers_after_upload(api_kb, developer_ctx_kb):
    ctx = developer_ctx_kb
    pid = await _project(api_kb, ctx)
    # need an available unit so the property agent surfaces the project
    await api_kb.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/units",
        headers=ctx["headers"],
        json={"unit_number": "T-1", "property_type": "apartment", "area": "150",
              "bedrooms": 3, "price": "8000000", "status": "available"},
    )
    assert (await _upload(api_kb, ctx, pid)).status_code == 201

    # brochure is in English; use overlapping English keywords for the fake embedder
    r = await api_kb.post(
        "/api/v1/chat",
        json={"message": "apartment in Taj City — what amenities (pool, gym, clubhouse)?"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert "rag" in body["route"]
    assert body["knowledge_result"]["has_support"] is True
    assert body["citations"]


async def test_delete_document_removes_chunks(api_kb, developer_ctx_kb):
    ctx = developer_ctx_kb
    pid = await _project(api_kb, ctx)
    doc_id = (await _upload(api_kb, ctx, pid)).json()["id"]

    from sqlalchemy import func, select

    from models.db_schemes.knowledge import DataChunk

    sm = api_kb._sessionmaker
    async with sm() as s:
        n = (await s.execute(select(func.count()).select_from(DataChunk).where(
            DataChunk.document_id == doc_id))).scalar_one()
    assert n >= 1

    r = await api_kb.delete(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/documents/{doc_id}",
        headers=ctx["headers"],
    )
    assert r.status_code == 204
    async with sm() as s:
        n2 = (await s.execute(select(func.count()).select_from(DataChunk).where(
            DataChunk.document_id == doc_id))).scalar_one()
    assert n2 == 0


async def test_empty_file_rejected(api_kb, developer_ctx_kb):
    ctx = developer_ctx_kb
    pid = await _project(api_kb, ctx)
    files = {"file": ("empty.txt", io.BytesIO(b""), "text/plain")}
    r = await api_kb.post(
        f"/api/v1/developer/{ctx['developer_id']}/projects/{pid}/documents",
        headers=ctx["headers"], files=files, data={"document_type": "faq"},
    )
    assert r.status_code == 422
