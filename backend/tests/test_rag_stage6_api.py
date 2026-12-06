from app.api import evaluation as evaluation_api
from app.api import rag as rag_api


def test_evaluation_dataset_endpoint(client):

    response = client.get("/api/v1/rag/evaluation/dataset")

    assert response.status_code == 200

    payload = response.json()

    assert payload["version"] == 1

    assert payload["query_count"] >= 8

    assert len(payload["queries"]) == payload["query_count"]


def test_search_forwards_retrieval_options(auth_client, monkeypatch):

    captured = {}

    def fake_search(**kwargs):

        captured.update(kwargs)

        return []

    monkeypatch.setattr(rag_api, "hybrid_search", fake_search)

    response = auth_client.post(
        "/api/v1/rag/search",
        json={
            "query": "python fastapi",
            "top_k": 3,
            "retrieval_mode": "bm25",
            "candidate_k": 9,
            "rrf_k": 40,
            "vector_weight": 0.5,
            "bm25_weight": 2.0,
            "rerank": True,
            "rerank_strategy": "lexical",
        },
    )

    assert response.status_code == 200

    assert captured["retrieval_mode"] == "bm25"

    assert captured["candidate_k"] == 9

    assert captured["rrf_k"] == 40

    assert captured["vector_weight"] == 0.5

    assert captured["bm25_weight"] == 2.0

    assert captured["rerank"] is True

    assert response.json()["retrieval_mode"] == "bm25"


def test_search_rejects_invalid_mode(auth_client):

    response = auth_client.post(
        "/api/v1/rag/search",
        json={
            "query": "python fastapi",
            "retrieval_mode": "semantic",
        },
    )

    assert response.status_code == 422


def test_ask_forwards_retrieval_options(auth_client, monkeypatch):

    captured = {}

    def fake_answer(**kwargs):

        captured.update(kwargs)

        return {
            "answer": "The candidate knows Python [S1].",
            "insufficient_evidence": False,
            "citations": [
                {
                    "source_id": "S1",
                    "document_id": "doc-1",
                    "filename": "resume.pdf",
                    "document_type": "resume",
                    "page_number": 1,
                    "chunk_index": 0,
                    "excerpt": "Python developer",
                }
            ],
            "retrieved_count": 1,
            "model": "test-model",
            "retrieval": {
                "mode": "hybrid",
                "reranked": True,
                "rerank_strategy": "lexical",
            },
        }

    monkeypatch.setattr(rag_api, "answer_question", fake_answer)

    response = auth_client.post(
        "/api/v1/rag/ask",
        json={
            "query": "Which languages does the candidate know?",
            "top_k": 4,
            "retrieval_mode": "hybrid",
            "rerank": True,
        },
    )

    assert response.status_code == 200

    assert captured["retrieval_mode"] == "hybrid"

    assert captured["rerank"] is True

    assert response.json()["retrieval"]["reranked"] is True


def test_evaluate_forwards_configs(auth_client, monkeypatch):

    captured = {}

    def fake_evaluate(**kwargs):

        captured.update(kwargs)

        return {
            "top_k": kwargs["top_k"],
            "query_count": len(kwargs["queries"]),
            "corpus_size": 2,
            "configs": [],
            "best_config": None,
        }

    monkeypatch.setattr(
        evaluation_api,
        "evaluate_retrieval",
        fake_evaluate,
    )

    response = auth_client.post(
        "/api/v1/rag/evaluate",
        json={
            "queries": [
                {
                    "id": "Q1",
                    "query": "python skills",
                    "relevant_terms": ["python"],
                }
            ],
            "top_k": 3,
            "configs": [
                {
                    "name": "hybrid-rerank",
                    "retrieval_mode": "hybrid",
                    "rerank": True,
                }
            ],
        },
    )

    assert response.status_code == 200

    assert captured["top_k"] == 3

    assert captured["queries"][0].id == "Q1"

    assert captured["queries"][0].relevant_terms == ("python",)

    assert captured["configs"][0].name == "hybrid-rerank"

    assert captured["configs"][0].rerank is True

    assert captured["include_answers"] is False


def test_evaluate_rejects_invalid_config(auth_client):

    response = auth_client.post(
        "/api/v1/rag/evaluate",
        json={
            "queries": [
                {
                    "query": "python skills",
                    "relevant_terms": ["python"],
                }
            ],
            "configs": [
                {
                    "name": "bad",
                    "retrieval_mode": "semantic",
                }
            ],
        },
    )

    assert response.status_code == 422


def test_evaluate_rejects_unlabelled_query(auth_client):

    response = auth_client.post(
        "/api/v1/rag/evaluate",
        json={
            "queries": [
                {
                    "query": "python skills",
                }
            ]
        },
    )

    assert response.status_code == 422
