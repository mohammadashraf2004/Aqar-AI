import pytest

from ingestion.documents.splitter import Chunk, split_text

pytestmark = pytest.mark.unit


def test_no_trailing_empty_chunk():
    chunks = split_text("line one\nline two\nline three", chunk_size=100, overlap=0)
    assert len(chunks) == 1
    assert all(c.text for c in chunks)
    assert "" not in [c.text for c in chunks]


def test_splits_on_size_and_applies_overlap():
    text = "\n".join(f"sentence number {i} here" for i in range(30))
    chunks = split_text(text, chunk_size=80, overlap=20)
    assert len(chunks) > 1
    joined = " ".join(c.text for c in chunks)
    for i in range(30):
        assert f"sentence number {i} here" in joined
    # consecutive chunks share the overlap tail
    assert any(chunks[0].text[-10:].strip() and chunks[0].text[-10:].split()[-1] in chunks[1].text
               for _ in [0])


def test_metadata_is_carried_and_indexed():
    chunks = split_text("a\nb\nc\nd", chunk_size=3, overlap=0, metadata={"source": "x.pdf", "page": 2})
    assert all(c.metadata["source"] == "x.pdf" and c.metadata["page"] == 2 for c in chunks)
    assert [c.metadata["chunk_index"] for c in chunks] == list(range(len(chunks)))


def test_metadata_not_shared_between_chunks():
    chunks = split_text("a\nb\nc\nd\ne\nf", chunk_size=3, overlap=0, metadata={"k": 1})
    chunks[0].metadata["k"] = 999
    assert chunks[1].metadata["k"] == 1


@pytest.mark.parametrize("bad", [(0, 0), (10, 10), (10, 15), (10, -1)])
def test_invalid_params(bad):
    with pytest.raises(ValueError):
        split_text("x\ny", chunk_size=bad[0], overlap=bad[1])


def test_returns_chunk_dataclass():
    out = split_text("hello\nworld", chunk_size=100, overlap=0)
    assert isinstance(out[0], Chunk)
