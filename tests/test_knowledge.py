from __future__ import annotations

import math
import zlib

import pytest
import pytest_asyncio

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


# ── deterministic fakes ───────────────────────────────────────────
class FakeEmbedding:
    embedding_size = 256

    def set_embedding_model(self, *a, **k):  # noqa: D401
        pass

    def embed_text(self, text, document_type=None):
        items = [text] if isinstance(text, str) else list(text)
        return [self._vec(t) for t in items]

    def _vec(self, t: str):
        v = [0.0] * self.embedding_size
        for tok in t.lower().split():
            v[zlib.adler32(tok.encode()) % self.embedding_size] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]


class _Sys:
    value = "system"


class FakeGen:
    class enums:  # noqa: N801
        SYSTEM = _Sys

    def process_text(self, t):
        return t[:500]

    def construct_prompt(self, prompt, role):
        return {"role": role, "content": prompt}

    def generate_text(self, prompt, chat_history=None, **k):
        return "GROUNDED ANSWER :: " + prompt[:50]


class FakeTemplates:
    def get(self, group, key, vars=None):
        vars = vars or {}
        return {
            "system_prompt": "SYSTEM",
            "document_prompt": f"[{vars.get('doc_num')}] {vars.get('chunk_text', '')}",
            "footer_prompt": f"Question: {vars.get('query')}",
        }[key]


@pytest_asyncio.fixture
async def kb(require_db):
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from sqlalchemy.pool import NullPool

    from core.config import get_settings
    from core.enums import DocumentType, DocumentVisibility, Language
    from models.db_schemes.developer import Developer
    from models.db_schemes.document import Document
    from models.db_schemes.knowledge import Asset, DataChunk, KnowledgeBase
    from services.knowledge.service import KnowledgeRetrievalService
    from stores.vectordb.providers.PGVectorProvider import PGVectorProvider

    engine = create_async_engine(get_settings().ASYNC_DATABASE_URL, poolclass=NullPool)
    sm = async_sessionmaker(engine, expire_on_commit=False)

    async with sm() as s:
        dev = Developer(name="D")
        s.add(dev)
        await s.flush()
        kb_row = KnowledgeBase(name="kb", developer_id=dev.id)
        s.add(kb_row)
        await s.flush()
        asset = Asset(kb_id=kb_row.id, asset_type="file", asset_name="brochure.pdf", asset_size=1)
        s.add(asset)
        await s.flush()
        doc = Document(
            kb_id=kb_row.id, developer_id=dev.id, title="Palm Hills Brochure",
            document_type=DocumentType.BROCHURE, language=Language.EN, source_name="brochure.pdf",
            visibility=DocumentVisibility.PUBLIC,
        )
        faq = Document(
            kb_id=kb_row.id, developer_id=dev.id, title="Palm Hills FAQ",
            document_type=DocumentType.FAQ, language=Language.EN, source_name="faq.md",
            visibility=DocumentVisibility.PUBLIC,
        )
        s.add_all([doc, faq])
        await s.flush()

        texts = [
            ("The compound features a large swimming pool, a lagoon, a gym and a clubhouse.", doc),
            ("Finishing is fully finished with air conditioning and smart-home wiring.", doc),
            ("Maintenance fee is 8 percent of the unit price, paid on delivery.", faq),
            ("Delivery of phase one is scheduled for the fourth quarter of 2027.", faq),
        ]
        chunk_ids = []
        for i, (txt, d) in enumerate(texts):
            c = DataChunk(
                chunk_text=txt, chunk_order=i, kb_id=kb_row.id, asset_id=asset.id,
                document_id=d.id,
                chunk_metadata={
                    "document_type": d.document_type.value,
                    "language": "en",
                    "developer_id": dev.id,
                },
            )
            s.add(c)
            await s.flush()
            chunk_ids.append(c.id)
        await s.commit()
        kb_id = kb_row.id
        dev_id = dev.id

    async with sm() as s:
        svc = KnowledgeRetrievalService(
            s,
            embedding_client=FakeEmbedding(),
            generation_client=FakeGen(),
            vectordb_client=PGVectorProvider(
                db_client=sm, default_vector_size=FakeEmbedding.embedding_size,
                distance_method="cosine", index_threshold=10_000,
            ),
            template_parser=FakeTemplates(),
        )
        n = await svc.index_chunk_rows(kb_id, chunk_ids)
        assert n == 4
        yield {
            "svc": svc,
            "kb_id": kb_id,
            "chunk_ids": chunk_ids,
            "developer_id": dev_id,
        }

    await engine.dispose()


async def test_retrieve_ranks_relevant_chunk_first(kb):
    from schemas.knowledge import RetrievalScope

    res = await kb["svc"].retrieve(
        kb["kb_id"], "swimming pool and gym", scope=RetrievalScope.public()
    )
    assert res.has_support is True
    assert res.chunks
    assert "swimming pool" in res.chunks[0].text.lower()
    c = res.chunks[0].citation
    assert c.document_title == "Palm Hills Brochure"
    assert c.developer_id is not None
    assert c.chunk_id in kb["chunk_ids"]


async def test_metadata_filter_restricts_to_document_type(kb):
    from core.enums import DocumentType
    from schemas.knowledge import KnowledgeFilters, RetrievalScope

    res = await kb["svc"].retrieve(
        kb["kb_id"], "maintenance fee delivery",
        scope=RetrievalScope.public(),
        filters=KnowledgeFilters(document_type=DocumentType.FAQ),
    )
    assert res.chunks
    assert all("percent" in c.text.lower() or "delivery" in c.text.lower() for c in res.chunks)


async def test_no_support_for_unrelated_query(kb):
    from schemas.knowledge import RetrievalScope

    res = await kb["svc"].retrieve(
        kb["kb_id"], "photosynthesis chlorophyll mitochondria", scope=RetrievalScope.public()
    )
    assert res.has_support is False
    assert res.chunks == []


async def test_answer_is_grounded_and_cited(kb):
    from schemas.knowledge import RetrievalScope

    ans = await kb["svc"].answer(
        kb["kb_id"], "is there a pool?", scope=RetrievalScope.public()
    )
    assert ans.has_support is True
    assert ans.answer and ans.answer.startswith("GROUNDED ANSWER")
    assert ans.chunks_used >= 1
    assert ans.citations and ans.citations[0].document_id is not None


async def test_answer_refuses_without_support(kb):
    from schemas.knowledge import RetrievalScope

    ans = await kb["svc"].answer(
        kb["kb_id"], "tesla roadster acceleration figures", scope=RetrievalScope.public()
    )
    assert ans.has_support is False
    assert ans.answer is None
    assert ans.citations == []
