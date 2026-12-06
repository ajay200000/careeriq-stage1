import pytest

from app.rag.bm25 import Bm25Index
from app.rag.fusion import reciprocal_rank_fusion
from app.rag.text import tokenize

CHUNKS = [
    {
        "chunk_id": "c1",
        "document_id": "r1",
        "filename": "resume.pdf",
        "document_type": "resume",
        "chunk_index": 0,
        "page_number": 1,
        "text": "Python FastAPI backend engineer with SQL experience",
    },
    {
        "chunk_id": "c2",
        "document_id": "r1",
        "filename": "resume.pdf",
        "document_type": "resume",
        "chunk_index": 1,
        "page_number": 2,
        "text": "React TypeScript frontend developer",
    },
    {
        "chunk_id": "c3",
        "document_id": "j1",
        "filename": "job.docx",
        "document_type": "job_description",
        "chunk_index": 0,
        "page_number": None,
        "text": "Kubernetes Docker AWS cloud infrastructure",
    },
]


def test_tokenizer_keeps_technology_names():

    assert tokenize("C++ and C# with Node.js") == [
        "c++",
        "c#",
        "node.js",
    ]

    assert tokenize("scikit-learn, FastAPI!") == [
        "scikit-learn",
        "fastapi",
    ]


def test_bm25_ranks_matching_chunk_first():

    index = Bm25Index(CHUNKS)

    results = index.search("python fastapi", top_k=3)

    assert results

    assert results[0]["chunk_id"] == "c1"

    assert results[0]["bm25_rank"] == 1

    assert results[0]["bm25_score"] > 0


def test_bm25_applies_metadata_filters():

    index = Bm25Index(CHUNKS)

    results = index.search(
        "python cloud",
        top_k=3,
        document_type="job_description",
    )

    assert [result["chunk_id"] for result in results] == ["c3"]


def test_bm25_returns_nothing_without_term_overlap():

    index = Bm25Index(CHUNKS)

    assert index.search("quantum entanglement", top_k=3) == []


def test_bm25_handles_empty_query_and_index():

    assert Bm25Index([]).search("python") == []

    assert Bm25Index(CHUNKS).search("   ") == []


def test_rrf_fuses_and_deduplicates_rankings():

    vector = [
        {"chunk_id": "c1", "text": "vector first"},
        {"chunk_id": "c2", "text": "vector second"},
    ]

    bm25 = [
        {"chunk_id": "c2", "text": "bm25 first"},
        {"chunk_id": "c3", "text": "bm25 second"},
    ]

    fused = reciprocal_rank_fusion(
        {"vector": vector, "bm25": bm25},
        k=60,
    )

    assert [entry["chunk_id"] for entry in fused] == [
        "c2",
        "c1",
        "c3",
    ]

    assert fused[0]["source_ranks"] == {
        "vector": 2,
        "bm25": 1,
    }

    assert fused[0]["retrieval_sources"] == ["bm25", "vector"]

    assert fused[0]["rrf_score"] == pytest.approx(
        (1 / 62) + (1 / 61),
        abs=1e-5,
    )


def test_rrf_respects_source_weights():

    vector = [{"chunk_id": "c1"}, {"chunk_id": "c2"}]

    bm25 = [{"chunk_id": "c2"}, {"chunk_id": "c3"}]

    fused = reciprocal_rank_fusion(
        {"vector": vector, "bm25": bm25},
        k=60,
        weights={"vector": 1.0, "bm25": 0.0},
    )

    assert [entry["chunk_id"] for entry in fused] == ["c1", "c2"]

    assert fused[0]["source_ranks"] == {"vector": 1}


def test_rrf_ignores_duplicate_ids_within_a_source():

    results = [
        {"chunk_id": "c1"},
        {"chunk_id": "c1"},
    ]

    fused = reciprocal_rank_fusion({"vector": results})

    assert len(fused) == 1

    assert fused[0]["rrf_score"] == pytest.approx(1 / 61, abs=1e-5)

    assert fused[0]["source_ranks"] == {"vector": 1}


def test_rrf_validation():

    with pytest.raises(ValueError):

        reciprocal_rank_fusion({"vector": []}, k=0)

    with pytest.raises(ValueError):

        reciprocal_rank_fusion(
            {"vector": []},
            weights={"vector": -1},
        )
