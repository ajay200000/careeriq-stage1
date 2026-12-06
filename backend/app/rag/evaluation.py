"""Retrieval and answer-quality evaluation for CareerIQ RAG."""

import json
import math
import re
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from app.rag.bm25 import get_bm25_index
from app.rag.hybrid import RETRIEVAL_MODES, hybrid_search
from app.rag.rerank import RERANK_STRATEGIES
from app.rag.text import token_set, tokenize

DEFAULT_DATASET_PATH = (
    Path(__file__).resolve().parent / "eval_data" / "sample_eval.jsonl"
)

DOCUMENT_TYPES = ("resume", "job_description")


# ---------------------------------------------------------------------------
# Dataset
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EvalQuery:
    """One labelled evaluation query."""

    query: str
    id: str = ""
    relevant_terms: tuple[str, ...] = ()
    relevant_chunk_ids: tuple[str, ...] = ()
    document_type: str | None = None
    expected_insufficient: bool | None = None
    match_all: bool = False

    def __post_init__(self):

        if not self.query.strip():
            raise ValueError("Evaluation query cannot be empty.")

        if not self.relevant_terms and not self.relevant_chunk_ids:
            raise ValueError(
                "Each evaluation query needs relevant_terms "
                "or relevant_chunk_ids."
            )

        if self.document_type and self.document_type not in DOCUMENT_TYPES:
            raise ValueError(
                f"Unknown document_type: {self.document_type}"
            )

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["relevant_terms"] = list(self.relevant_terms)
        payload["relevant_chunk_ids"] = list(self.relevant_chunk_ids)
        return payload


def _string_tuple(payload: dict[str, Any], key: str) -> tuple[str, ...]:

    value = payload.get(key) or []

    if not isinstance(value, list) or not all(
        isinstance(item, str) for item in value
    ):
        raise ValueError(f"{key} must be a list of strings.")

    return tuple(value)


def eval_query_from_dict(
    payload: dict[str, Any],
    default_id: str = "",
) -> EvalQuery:
    """Build an :class:`EvalQuery` from a JSON object."""

    query = payload.get("query")

    if not isinstance(query, str):
        raise TypeError("Evaluation query is missing a query string.")

    return EvalQuery(
        query=query,
        id=str(payload.get("id") or default_id),
        relevant_terms=_string_tuple(payload, "relevant_terms"),
        relevant_chunk_ids=_string_tuple(payload, "relevant_chunk_ids"),
        document_type=payload.get("document_type"),
        expected_insufficient=payload.get("expected_insufficient"),
        match_all=bool(payload.get("match_all", False)),
    )


def load_eval_dataset(
    path: str | Path | None = None,
) -> list[EvalQuery]:
    """Load a JSONL evaluation dataset (comments and blank lines allowed)."""

    dataset_path = Path(path) if path else DEFAULT_DATASET_PATH

    if not dataset_path.exists():
        raise ValueError(f"Evaluation dataset not found: {dataset_path}")

    queries: list[EvalQuery] = []

    for line_number, line in enumerate(
        dataset_path.read_text(encoding="utf-8").splitlines(),
        start=1,
    ):

        line = line.strip()

        if not line or line.startswith("#"):
            continue

        try:

            payload = json.loads(line)

        except json.JSONDecodeError as exc:

            raise ValueError(
                f"Invalid JSON on line {line_number} of {dataset_path.name}."
            ) from exc

        if not isinstance(payload, dict):
            raise TypeError(
                f"Line {line_number} must contain a JSON object."
            )

        queries.append(
            eval_query_from_dict(
                payload,
                default_id=f"Q{len(queries) + 1}",
            )
        )

    if not queries:
        raise ValueError("Evaluation dataset is empty.")

    return queries


def default_dataset() -> list[EvalQuery]:
    """Return the bundled CareerIQ evaluation dataset."""

    return load_eval_dataset()


# ---------------------------------------------------------------------------
# Relevance and ranking metrics
# ---------------------------------------------------------------------------


def _term_matches(term: str, text: str) -> bool:
    """Return True when every token of ``term`` occurs in ``text``."""

    term_tokens = tokenize(term)

    if not term_tokens:
        return False

    text_tokens = token_set(text)

    return all(token in text_tokens for token in term_tokens)


def is_relevant(
    chunk: dict[str, Any],
    query: EvalQuery,
) -> bool:
    """Judge whether a retrieved chunk satisfies the query labels."""

    if query.relevant_chunk_ids:

        return chunk.get("chunk_id") in set(query.relevant_chunk_ids)

    text = chunk.get("text", "")

    matches = sum(
        1
        for term in query.relevant_terms
        if _term_matches(term, text)
    )

    if query.match_all:
        return matches == len(query.relevant_terms)

    return matches >= 1


def precision_at_k(relevance: Sequence[bool], k: int) -> float:
    """Fraction of the top-k results that are relevant."""

    if k < 1:
        raise ValueError("k must be at least 1.")

    top = list(relevance[:k])

    return sum(top) / k


def recall_at_k(
    relevance: Sequence[bool],
    k: int,
    total_relevant: int,
) -> float:
    """Fraction of all relevant chunks found in the top-k results."""

    if k < 1:
        raise ValueError("k must be at least 1.")

    if total_relevant <= 0:
        return 0.0

    hits = sum(list(relevance[:k]))

    return min(1.0, hits / total_relevant)


def mrr_at_k(relevance: Sequence[bool], k: int) -> float:
    """Reciprocal rank of the first relevant result."""

    if k < 1:
        raise ValueError("k must be at least 1.")

    for index, relevant in enumerate(relevance[:k], start=1):

        if relevant:
            return 1.0 / index

    return 0.0


def ndcg_at_k(relevance: Sequence[bool], k: int) -> float:
    """Binary-gain normalised discounted cumulative gain."""

    if k < 1:
        raise ValueError("k must be at least 1.")

    top = list(relevance[:k])

    dcg = sum(
        (1.0 if relevant else 0.0) / _discount(index)
        for index, relevant in enumerate(top, start=1)
    )

    ideal_hits = min(sum(top), k)

    ideal = sum(
        1.0 / _discount(index)
        for index in range(1, ideal_hits + 1)
    )

    return dcg / ideal if ideal else 0.0


def _discount(rank: int) -> float:
    # log2(rank + 1): rank 1 -> log2(2) = 1.
    return math.log2(rank + 1)


def hit_rate_at_k(relevance: Sequence[bool], k: int) -> float:
    """Return 1.0 when at least one relevant chunk was retrieved."""

    return 1.0 if any(relevance[:k]) else 0.0


def retrieval_metrics(
    relevance: Sequence[bool],
    k: int,
    total_relevant: int,
) -> dict[str, float]:
    """Compute the standard retrieval metric set for one query."""

    return {
        "precision_at_k": round(precision_at_k(relevance, k), 4),
        "recall_at_k": round(
            recall_at_k(relevance, k, total_relevant),
            4,
        ),
        "mrr": round(mrr_at_k(relevance, k), 4),
        "ndcg_at_k": round(ndcg_at_k(relevance, k), 4),
        "hit_rate": round(hit_rate_at_k(relevance, k), 4),
    }


# ---------------------------------------------------------------------------
# Retrieval configurations and runner
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RetrievalConfig:
    """One retrieval pipeline under evaluation."""

    name: str
    retrieval_mode: str = "hybrid"
    rerank: bool = False
    rerank_strategy: str = "lexical"
    vector_weight: float = 1.0
    bm25_weight: float = 1.0
    rrf_k: int = 60

    def __post_init__(self):

        if not self.name.strip():
            raise ValueError("Retrieval config needs a name.")

        if self.retrieval_mode not in RETRIEVAL_MODES:
            raise ValueError(
                f"Unsupported retrieval mode: {self.retrieval_mode}"
            )

        if self.rerank_strategy not in RERANK_STRATEGIES:
            raise ValueError(
                f"Unsupported rerank strategy: {self.rerank_strategy}"
            )

        if self.vector_weight < 0 or self.bm25_weight < 0:
            raise ValueError("Retrieval weights cannot be negative.")


def default_configs() -> list[RetrievalConfig]:
    """The four Stage 6 retrieval configurations."""

    return [
        RetrievalConfig(name="vector", retrieval_mode="vector"),
        RetrievalConfig(name="bm25", retrieval_mode="bm25"),
        RetrievalConfig(name="hybrid", retrieval_mode="hybrid"),
        RetrievalConfig(
            name="hybrid_rerank",
            retrieval_mode="hybrid",
            rerank=True,
        ),
    ]


SearchFunction = Callable[..., list[dict[str, Any]]]
AnswerFunction = Callable[..., dict[str, Any]]


def _default_search(
    query: str,
    top_k: int,
    document_type: str | None,
    config: RetrievalConfig,
    owner_id: str | None,
) -> list[dict[str, Any]]:

    return hybrid_search(
        query=query,
        top_k=top_k,
        document_type=document_type,
        owner_id=owner_id,
        retrieval_mode=config.retrieval_mode,
        rerank=config.rerank,
        rerank_strategy=config.rerank_strategy,
        vector_weight=config.vector_weight,
        bm25_weight=config.bm25_weight,
        rrf_k=config.rrf_k,
    )


def _mean(values: list[float]) -> float | None:

    if not values:
        return None

    return round(sum(values) / len(values), 4)


def _retrieved_summary(
    chunk: dict[str, Any],
    relevant: bool,
) -> dict[str, Any]:
    """Keep evaluation output compact while preserving diagnostics."""

    return {
        "chunk_id": chunk.get("chunk_id"),
        "document_id": chunk.get("document_id"),
        "filename": chunk.get("filename"),
        "document_type": chunk.get("document_type"),
        "page_number": chunk.get("page_number"),
        "chunk_index": chunk.get("chunk_index"),
        "relevant": relevant,
        "final_rank": chunk.get("final_rank"),
        "rrf_score": chunk.get("rrf_score"),
        "cosine_similarity": chunk.get("cosine_similarity"),
        "bm25_score": chunk.get("bm25_score"),
        "rerank_score": chunk.get("rerank_score"),
    }


def evaluate_retrieval(
    queries: list[EvalQuery],
    top_k: int = 5,
    configs: list[RetrievalConfig] | None = None,
    corpus: list[dict[str, Any]] | None = None,
    search_fn: SearchFunction | None = None,
    include_answers: bool = False,
    answer_fn: AnswerFunction | None = None,
    owner_id: str | None = None,
) -> dict[str, Any]:
    """Evaluate retrieval configurations against a labelled dataset.

    ``search_fn`` and ``corpus`` are injectable so the evaluator can be
    tested without loading models or a vector store.
    """

    if not queries:
        raise ValueError("At least one evaluation query is required.")

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    configs = configs or default_configs()

    if not configs:
        raise ValueError("At least one retrieval config is required.")

    if corpus is None:

        corpus = get_bm25_index().chunks

        if owner_id is not None:
            corpus = [
                chunk
                for chunk in corpus
                if chunk.get("owner_id", "legacy") == owner_id
            ]

    if not corpus:
        raise ValueError("No indexed documents available.")

    search = search_fn or (
        lambda query, top_k, document_type, config: _default_search(
            query=query,
            top_k=top_k,
            document_type=document_type,
            config=config,
            owner_id=owner_id,
        )
    )

    metric_names = [
        "precision_at_k",
        "recall_at_k",
        "mrr",
        "ndcg_at_k",
        "hit_rate",
    ]

    config_results = []

    for config in configs:

        per_query = []

        collected: dict[str, list[float]] = {
            name: [] for name in metric_names
        }

        for position, item in enumerate(queries, start=1):

            results = search(
                item.query,
                top_k,
                item.document_type,
                config,
            )

            relevance = [
                is_relevant(chunk, item)
                for chunk in results
            ]

            total_relevant = sum(
                1 for chunk in corpus if is_relevant(chunk, item)
            )

            metrics = retrieval_metrics(
                relevance,
                top_k,
                total_relevant,
            )

            for name in metric_names:
                collected[name].append(metrics[name])

            per_query.append(
                {
                    "query_id": item.id or f"Q{position}",
                    "query": item.query,
                    "total_relevant": total_relevant,
                    "metrics": metrics,
                    "retrieved": [
                        _retrieved_summary(chunk, relevant)
                        for chunk, relevant in zip(
                            results,
                            relevance,
                            strict=False,
                        )
                    ],
                }
            )

        config_results.append(
            {
                "name": config.name,
                "retrieval_mode": config.retrieval_mode,
                "rerank": config.rerank,
                "rerank_strategy": config.rerank_strategy,
                "aggregate": {
                    name: _mean(values)
                    for name, values in collected.items()
                },
                "per_query": per_query,
            }
        )

    ranked_configs = sorted(
        config_results,
        key=lambda entry: (
            entry["aggregate"]["ndcg_at_k"] or 0.0,
            entry["aggregate"]["mrr"] or 0.0,
            entry["aggregate"]["recall_at_k"] or 0.0,
        ),
        reverse=True,
    )

    response: dict[str, Any] = {
        "top_k": top_k,
        "query_count": len(queries),
        "corpus_size": len(corpus),
        "configs": config_results,
        "best_config": ranked_configs[0]["name"] if ranked_configs else None,
    }

    if include_answers:

        best_name = response["best_config"]

        best_config = next(
            config for config in configs if config.name == best_name
        )

        response["answer_quality"] = evaluate_answers(
            queries=queries,
            config=best_config,
            top_k=top_k,
            answer_fn=answer_fn,
            owner_id=owner_id,
        )

    return response


# ---------------------------------------------------------------------------
# Answer quality
# ---------------------------------------------------------------------------


def _citation_supports(
    citation: dict[str, Any],
    query: EvalQuery,
) -> bool | None:
    """Check a citation excerpt against the query's relevance labels."""

    if not query.relevant_terms:
        return None

    excerpt = citation.get("excerpt", "")

    matches = sum(
        1
        for term in query.relevant_terms
        if _term_matches(term, excerpt)
    )

    if query.match_all:
        return matches == len(query.relevant_terms)

    return matches >= 1


def score_answer_quality(
    item: EvalQuery,
    result: dict[str, Any],
) -> dict[str, Any]:
    """Score one grounded answer with transparent lexical heuristics.

    These metrics are cheaper than LLM-as-judge evaluation and are meant
    as regression signals, not proof of factual correctness.
    """

    answer = result.get("answer") or ""

    citations = result.get("citations") or []

    insufficient = bool(result.get("insufficient_evidence"))

    # Citation markers are added by the answer service, not by the model.
    answer_tokens = token_set(
        re.sub(r"\[S\d+\]", " ", answer)
    )

    query_tokens = token_set(item.query)

    excerpt_tokens = token_set(
        " ".join(
            citation.get("excerpt", "")
            for citation in citations
        )
    )

    answer_relevance = (
        len(answer_tokens & query_tokens) / len(query_tokens)
        if query_tokens
        else 0.0
    )

    groundedness = (
        len(answer_tokens & excerpt_tokens) / len(answer_tokens)
        if answer_tokens
        else 0.0
    )

    support_flags = [
        flag
        for flag in (
            _citation_supports(citation, item)
            for citation in citations
        )
        if flag is not None
    ]

    citation_precision = (
        sum(1 for flag in support_flags if flag) / len(support_flags)
        if support_flags
        else None
    )

    insufficient_correct = None

    if item.expected_insufficient is not None:
        insufficient_correct = (
            insufficient == item.expected_insufficient
        )

    return {
        "answer_relevance": round(answer_relevance, 4),
        "groundedness": round(groundedness, 4),
        "citation_precision": (
            round(citation_precision, 4)
            if citation_precision is not None
            else None
        ),
        "citation_count": len(citations),
        "insufficient_evidence": insufficient,
        "insufficient_correct": insufficient_correct,
    }


def evaluate_answers(
    queries: list[EvalQuery],
    config: RetrievalConfig,
    top_k: int = 5,
    answer_fn: AnswerFunction | None = None,
    owner_id: str | None = None,
) -> dict[str, Any]:
    """Run the answer pipeline and aggregate answer-quality metrics."""

    if answer_fn is None:

        from app.rag.answer_service import answer_question

        answer_fn = answer_question

    per_query = []

    for position, item in enumerate(queries, start=1):

        result = answer_fn(
            query=item.query,
            top_k=top_k,
            document_type=item.document_type,
            owner_id=owner_id,
            retrieval_mode=config.retrieval_mode,
            rerank=config.rerank,
            rerank_strategy=config.rerank_strategy,
            vector_weight=config.vector_weight,
            bm25_weight=config.bm25_weight,
            rrf_k=config.rrf_k,
        )

        scores = score_answer_quality(item, result)

        per_query.append(
            {
                "query_id": item.id or f"Q{position}",
                "query": item.query,
                **scores,
            }
        )

    def mean_key(key: str) -> float | None:

        values = [
            entry[key]
            for entry in per_query
            if isinstance(entry.get(key), (int, float))
            and not isinstance(entry.get(key), bool)
        ]

        return _mean([float(value) for value in values])

    insufficient_flags = [
        entry["insufficient_correct"]
        for entry in per_query
        if entry["insufficient_correct"] is not None
    ]

    return {
        "config": config.name,
        "query_count": len(queries),
        "aggregate": {
            "answer_relevance": mean_key("answer_relevance"),
            "groundedness": mean_key("groundedness"),
            "citation_precision": mean_key("citation_precision"),
            "average_citation_count": mean_key("citation_count"),
            "insufficient_accuracy": (
                round(
                    sum(1 for flag in insufficient_flags if flag)
                    / len(insufficient_flags),
                    4,
                )
                if insufficient_flags
                else None
            ),
        },
        "per_query": per_query,
    }
