import pytest

from app.rag import rerank as rerank_module
from app.rag.rerank import lexical_relevance, rerank_chunks

CHUNKS = [
    {
        "chunk_id": "c1",
        "text": "React TypeScript frontend developer",
        "rrf_score": 0.03,
    },
    {
        "chunk_id": "c2",
        "text": "Python FastAPI backend engineer",
        "rrf_score": 0.02,
    },
    {
        "chunk_id": "c3",
        "text": "Python machine learning engineer",
        "rrf_score": 0.01,
    },
]


def test_lexical_relevance_rewards_term_coverage():

    assert lexical_relevance(
        "python fastapi",
        "Python FastAPI backend engineer",
    ) == 1.0

    assert lexical_relevance(
        "python fastapi",
        "React TypeScript frontend developer",
    ) == 0.0


def test_lexical_relevance_rewards_exact_phrase():

    phrase_match = lexical_relevance(
        "machine learning",
        "Python machine learning engineer",
    )

    coverage_only = lexical_relevance(
        "learning machine",
        "Python machine learning engineer",
    )

    assert phrase_match > coverage_only


def test_rerank_orders_relevant_candidates_first():

    results, strategy = rerank_chunks(
        query="python",
        chunks=CHUNKS,
        strategy="lexical",
    )

    assert strategy == "lexical"

    assert [result["chunk_id"] for result in results] == [
        "c2",
        "c3",
        "c1",
    ]

    # Equal lexical scores are broken by the incoming RRF score.
    assert results[0]["rerank_score"] == results[1]["rerank_score"] == 1.0


def test_rerank_respects_top_n():

    results, _ = rerank_chunks(
        query="python",
        chunks=CHUNKS,
        top_n=1,
        strategy="lexical",
    )

    assert len(results) == 1

    assert results[0]["chunk_id"] == "c2"


def test_rerank_none_preserves_order():

    results, strategy = rerank_chunks(
        query="python",
        chunks=CHUNKS,
        strategy="none",
    )

    assert strategy == "none"

    assert [result["chunk_id"] for result in results] == [
        "c1",
        "c2",
        "c3",
    ]


def test_cross_encoder_falls_back_to_lexical(monkeypatch):

    def unavailable(query, texts):

        raise RuntimeError("model unavailable")

    monkeypatch.setattr(
        rerank_module,
        "_cross_encoder_scores",
        unavailable,
    )

    results, strategy = rerank_chunks(
        query="python",
        chunks=CHUNKS,
        strategy="cross_encoder",
    )

    assert strategy == "lexical_fallback"

    assert results[0]["chunk_id"] == "c2"


def test_rerank_rejects_unknown_strategy():

    with pytest.raises(ValueError):

        rerank_chunks(
            query="python",
            chunks=CHUNKS,
            strategy="unknown",
        )
