import pytest

from app.rag import hybrid

VECTOR_RESULTS = [
    {
        "chunk_id": "c1",
        "document_id": "r1",
        "filename": "resume.pdf",
        "document_type": "resume",
        "chunk_index": 0,
        "page_number": 1,
        "text": "Python FastAPI backend engineer",
        "cosine_similarity": 0.91,
    },
    {
        "chunk_id": "c2",
        "document_id": "r1",
        "filename": "resume.pdf",
        "document_type": "resume",
        "chunk_index": 1,
        "page_number": 2,
        "text": "React TypeScript frontend developer",
        "cosine_similarity": 0.84,
    },
]


BM25_RESULTS = [
    {
        "chunk_id": "c2",
        "document_id": "r1",
        "filename": "resume.pdf",
        "document_type": "resume",
        "chunk_index": 1,
        "page_number": 2,
        "text": "React TypeScript frontend developer",
        "bm25_score": 4.2,
        "bm25_rank": 1,
    },
    {
        "chunk_id": "c3",
        "document_id": "r2",
        "filename": "job.docx",
        "document_type": "job_description",
        "chunk_index": 0,
        "page_number": None,
        "text": "Python machine learning engineer",
        "bm25_score": 2.1,
        "bm25_rank": 2,
    },
]


class FakeBm25Index:

    size = 3

    def search(
        self,
        query,
        top_k=5,
        document_id=None,
        document_type=None,
        owner_id=None,
    ):
        return BM25_RESULTS[:top_k]


@pytest.fixture
def fake_sources(monkeypatch):

    calls = {"vector": [], "bm25": []}

    def fake_vector_search(**kwargs):

        calls["vector"].append(kwargs)

        return [dict(result) for result in VECTOR_RESULTS[: kwargs["top_k"]]]

    def fake_get_bm25_index():

        return FakeBm25Index()

    monkeypatch.setattr(hybrid, "vector_search", fake_vector_search)

    monkeypatch.setattr(hybrid, "get_bm25_index", fake_get_bm25_index)

    return calls


def test_hybrid_fuses_vector_and_bm25(fake_sources):

    results = hybrid.hybrid_search("python developer", top_k=3)

    assert [result["chunk_id"] for result in results] == [
        "c2",
        "c1",
        "c3",
    ]

    assert results[0]["retrieval_sources"] == ["bm25", "vector"]

    assert results[0]["source_ranks"] == {
        "vector": 2,
        "bm25": 1,
    }

    assert results[0]["final_rank"] == 1

    assert results[0]["retrieval_mode"] == "hybrid"

    assert results[0]["rrf_score"] > 0


def test_hybrid_uses_deeper_candidate_pool(fake_sources):

    hybrid.hybrid_search("python", top_k=2)

    assert fake_sources["vector"][0]["top_k"] == 8

    custom_calls = []

    def fake_vector_search(**kwargs):

        custom_calls.append(kwargs)

        return VECTOR_RESULTS

    monkeypatch = pytest.MonkeyPatch()

    try:

        monkeypatch.setattr(hybrid, "vector_search", fake_vector_search)

        hybrid.hybrid_search("python", top_k=2, candidate_k=7)

    finally:

        monkeypatch.undo()

    assert custom_calls[0]["top_k"] == 7


def test_vector_only_mode_skips_bm25(fake_sources):

    results = hybrid.hybrid_search(
        "python",
        top_k=2,
        retrieval_mode="vector",
    )

    assert [result["chunk_id"] for result in results] == ["c1", "c2"]

    assert results[0]["retrieval_mode"] == "vector"

    assert results[0]["vector_rank"] == 1

    assert results[0]["rrf_score"] is None

    assert all("source_ranks" not in result for result in results)


def test_bm25_only_mode_skips_vector(fake_sources):

    results = hybrid.hybrid_search(
        "react",
        top_k=2,
        retrieval_mode="bm25",
    )

    assert [result["chunk_id"] for result in results] == ["c2", "c3"]

    assert results[0]["retrieval_mode"] == "bm25"

    assert fake_sources["vector"] == []


def test_hybrid_reranks_candidates(fake_sources):

    results = hybrid.hybrid_search(
        "python",
        top_k=2,
        rerank=True,
        rerank_strategy="lexical",
    )

    # c1 and c3 contain "python"; c2 does not.
    assert [result["chunk_id"] for result in results] == ["c1", "c3"]

    assert all(result["reranked"] for result in results)

    assert all(result["rerank_strategy"] == "lexical" for result in results)

    assert all(result["rerank_score"] == 1.0 for result in results)


def test_hybrid_without_rerank_preserves_fusion_order(fake_sources):

    results = hybrid.hybrid_search("python", top_k=3)

    assert results[0]["chunk_id"] == "c2"

    assert all(result["reranked"] is False for result in results)

    assert all(result["rerank_strategy"] is None for result in results)


def test_hybrid_validation(fake_sources):

    with pytest.raises(ValueError):

        hybrid.hybrid_search("python", retrieval_mode="semantic")

    with pytest.raises(ValueError):

        hybrid.hybrid_search("python", top_k=5, candidate_k=2)

    with pytest.raises(ValueError):

        hybrid.hybrid_search("   ")

    with pytest.raises(ValueError):

        hybrid.hybrid_search(
            "python",
            vector_weight=0,
            bm25_weight=0,
        )

    with pytest.raises(ValueError):

        hybrid.hybrid_search(
            "python",
            rerank=True,
            rerank_strategy="magic",
        )


def test_bm25_mode_requires_indexed_documents(monkeypatch):

    class EmptyIndex:

        size = 0

    monkeypatch.setattr(hybrid, "get_bm25_index", lambda: EmptyIndex())

    with pytest.raises(ValueError, match="No indexed documents"):

        hybrid.hybrid_search("python", retrieval_mode="bm25")
