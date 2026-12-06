import json

import pytest

from app.rag.evaluation import (
    EvalQuery,
    RetrievalConfig,
    default_configs,
    default_dataset,
    eval_query_from_dict,
    evaluate_answers,
    evaluate_retrieval,
    is_relevant,
    load_eval_dataset,
    mrr_at_k,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    retrieval_metrics,
    score_answer_quality,
)

CORPUS = [
    {
        "chunk_id": "c1",
        "document_id": "r1",
        "filename": "resume.pdf",
        "document_type": "resume",
        "chunk_index": 0,
        "page_number": 1,
        "text": "Python FastAPI backend developer",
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
        "text": "Python and AWS required",
    },
]


def test_precision_recall_mrr_and_ndcg():

    relevance = [True, False, True, False]

    assert precision_at_k(relevance, 3) == pytest.approx(2 / 3)

    assert recall_at_k(relevance, 3, 4) == pytest.approx(0.5)

    assert mrr_at_k(relevance, 3) == 1.0

    assert ndcg_at_k(relevance, 3) == pytest.approx(
        1.5 / (1 + (1 / 1.58496)),
        abs=1e-4,
    )


def test_metrics_handle_empty_relevance():

    relevance = [False, False, False]

    assert precision_at_k(relevance, 3) == 0.0
    assert recall_at_k(relevance, 3, 2) == 0.0
    assert mrr_at_k(relevance, 3) == 0.0
    assert ndcg_at_k(relevance, 3) == 0.0

    assert recall_at_k(relevance, 3, 0) == 0.0

    with pytest.raises(ValueError):
        precision_at_k(relevance, 0)


def test_retrieval_metrics_shape():

    metrics = retrieval_metrics([True, False], 2, 2)

    assert set(metrics) == {
        "precision_at_k",
        "recall_at_k",
        "mrr",
        "ndcg_at_k",
        "hit_rate",
    }

    assert metrics["hit_rate"] == 1.0


def test_is_relevant_uses_terms_and_match_all():

    chunk = {"chunk_id": "c1", "text": "Python and FastAPI"}

    any_match = EvalQuery(
        query="languages",
        relevant_terms=("python", "kubernetes"),
    )

    all_match = EvalQuery(
        query="languages",
        relevant_terms=("python", "fastapi"),
        match_all=True,
    )

    assert is_relevant(chunk, any_match) is True

    assert is_relevant(
        chunk,
        EvalQuery(
            query="languages",
            relevant_terms=("python", "kubernetes"),
            match_all=True,
        ),
    ) is False

    assert is_relevant(chunk, all_match) is True


def test_is_relevant_prefers_explicit_chunk_ids():

    query = EvalQuery(
        query="anything",
        relevant_chunk_ids=("c2",),
    )

    assert is_relevant({"chunk_id": "c2", "text": "Python"}, query) is True

    assert is_relevant({"chunk_id": "c1", "text": "Python"}, query) is False


def test_eval_query_validation():

    with pytest.raises(ValueError):

        EvalQuery(query="")

    with pytest.raises(ValueError):

        EvalQuery(query="python")

    with pytest.raises(ValueError):

        EvalQuery(
            query="python",
            relevant_terms=("python",),
            document_type="cover_letter",
        )


def test_eval_query_from_dict():

    query = eval_query_from_dict(
        {
            "query": "Which languages?",
            "relevant_terms": ["python"],
            "match_all": True,
        },
        default_id="Q9",
    )

    assert query.id == "Q9"
    assert query.relevant_terms == ("python",)
    assert query.match_all is True


def test_default_dataset_loads():

    queries = default_dataset()

    assert len(queries) >= 8

    assert all(query.relevant_terms for query in queries)


def test_load_eval_dataset_reports_bad_json(tmp_path):

    path = tmp_path / "dataset.jsonl"

    path.write_text(
        '{"query": "python", "relevant_terms": ["python"]}\nnot json\n',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Invalid JSON on line 2"):

        load_eval_dataset(path)


def test_load_eval_dataset_accepts_comments(tmp_path):

    path = tmp_path / "dataset.jsonl"

    path.write_text(
        '# comment\n{"id": "Q1", "query": "python?", '
        '"relevant_terms": ["python"]}\n',
        encoding="utf-8",
    )

    queries = load_eval_dataset(path)

    assert len(queries) == 1

    assert queries[0].id == "Q1"


def test_evaluate_retrieval_aggregates_configs():

    queries = [
        EvalQuery(
            id="Q1",
            query="python developer",
            relevant_terms=("python",),
        )
    ]

    calls = []

    def fake_search(query, top_k, document_type, config):

        calls.append((config.name, document_type, top_k))

        if config.name == "bm25":

            return [CORPUS[1], CORPUS[0]]

        return [CORPUS[0], CORPUS[1]]

    result = evaluate_retrieval(
        queries=queries,
        top_k=2,
        corpus=CORPUS,
        search_fn=fake_search,
    )

    assert result["query_count"] == 1

    assert result["corpus_size"] == 3

    assert len(result["configs"]) == 4

    assert len(calls) == 4

    assert result["best_config"] in {
        "vector",
        "hybrid",
        "hybrid_rerank",
    }

    vector = next(
        config
        for config in result["configs"]
        if config["name"] == "vector"
    )

    assert vector["aggregate"]["precision_at_k"] == 0.5

    assert vector["aggregate"]["recall_at_k"] == 0.5

    assert vector["aggregate"]["ndcg_at_k"] == 1.0

    assert vector["per_query"][0]["retrieved"][0]["relevant"] is True

    bm25 = next(
        config
        for config in result["configs"]
        if config["name"] == "bm25"
    )

    assert bm25["aggregate"]["mrr"] == 0.5


def test_evaluate_retrieval_requires_corpus():

    queries = [
        EvalQuery(
            query="python",
            relevant_terms=("python",),
        )
    ]

    with pytest.raises(ValueError, match="No indexed documents"):

        evaluate_retrieval(
            queries=queries,
            corpus=[],
            search_fn=lambda *args: [],
        )


def test_retrieval_config_validation():

    with pytest.raises(ValueError):

        RetrievalConfig(name="")

    with pytest.raises(ValueError):

        RetrievalConfig(name="bad", retrieval_mode="semantic")

    assert [config.name for config in default_configs()] == [
        "vector",
        "bm25",
        "hybrid",
        "hybrid_rerank",
    ]


def test_score_answer_quality():

    query = EvalQuery(
        query="python fastapi experience",
        relevant_terms=("python",),
        expected_insufficient=False,
    )

    result = {
        "answer": "Python developer with FastAPI experience",
        "insufficient_evidence": False,
        "citations": [
            {
                "source_id": "S1",
                "excerpt": "Python FastAPI engineer",
            }
        ],
    }

    scores = score_answer_quality(query, result)

    assert scores["answer_relevance"] == 1.0

    assert scores["groundedness"] == 0.5

    assert scores["citation_precision"] == 1.0

    assert scores["citation_count"] == 1

    assert scores["insufficient_correct"] is True


def test_score_answer_quality_penalises_unsupported_citations():

    query = EvalQuery(
        query="python",
        relevant_terms=("python",),
        expected_insufficient=True,
    )

    result = {
        "answer": "The candidate knows Python.",
        "insufficient_evidence": False,
        "citations": [
            {
                "source_id": "S1",
                "excerpt": "React frontend developer",
            }
        ],
    }

    scores = score_answer_quality(query, result)

    assert scores["citation_precision"] == 0.0

    assert scores["insufficient_correct"] is False


def test_evaluate_answers_aggregates():

    queries = [
        EvalQuery(
            query="python fastapi experience",
            relevant_terms=("python",),
            expected_insufficient=False,
        ),
        EvalQuery(
            query="python fastapi experience",
            relevant_terms=("python",),
            expected_insufficient=False,
        ),
    ]

    answer = {
        "answer": "Python developer with FastAPI experience",
        "insufficient_evidence": False,
        "citations": [
            {
                "source_id": "S1",
                "excerpt": "Python FastAPI engineer",
            }
        ],
    }

    def fake_answer(**kwargs):

        return answer

    result = evaluate_answers(
        queries=queries,
        config=RetrievalConfig(name="hybrid"),
        top_k=3,
        answer_fn=fake_answer,
    )

    assert result["config"] == "hybrid"

    assert result["query_count"] == 2

    assert result["aggregate"]["answer_relevance"] == 1.0

    assert result["aggregate"]["groundedness"] == 0.5

    assert result["aggregate"]["citation_precision"] == 1.0

    assert result["aggregate"]["insufficient_accuracy"] == 1.0


def test_score_answer_quality_handles_missing_optional_fields():

    query = EvalQuery(
        query="python",
        relevant_terms=("python",),
    )

    scores = score_answer_quality(
        query,
        {
            "answer": "",
            "insufficient_evidence": True,
            "citations": [],
        },
    )

    assert scores["answer_relevance"] == 0.0

    assert scores["groundedness"] == 0.0

    assert scores["citation_precision"] is None

    assert scores["insufficient_correct"] is None

    assert json.dumps(scores)
