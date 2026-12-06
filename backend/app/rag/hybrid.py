"""Hybrid dense + lexical retrieval with optional reranking."""

from typing import Any

from app.rag.bm25 import get_bm25_index
from app.rag.fusion import reciprocal_rank_fusion
from app.rag.pipeline import search_documents as vector_search
from app.rag.rerank import RERANK_STRATEGIES, rerank_chunks

RETRIEVAL_MODES = ("vector", "bm25", "hybrid")

DEFAULT_CANDIDATE_MULTIPLIER = 4

MAX_CANDIDATE_K = 100


def _with_source_rank(
    results: list[dict[str, Any]],
    source: str,
) -> list[dict[str, Any]]:
    """Annotate a single retrieval source with its rank."""

    annotated = []

    for rank, result in enumerate(results, start=1):

        item = dict(result)

        item[f"{source}_rank"] = rank

        item["retrieval_sources"] = [source]

        annotated.append(item)

    return annotated


def hybrid_search(
    query: str,
    top_k: int = 5,
    document_id: str | None = None,
    document_type: str | None = None,
    owner_id: str | None = None,
    retrieval_mode: str = "hybrid",
    candidate_k: int | None = None,
    rrf_k: int = 60,
    vector_weight: float = 1.0,
    bm25_weight: float = 1.0,
    rerank: bool = False,
    rerank_strategy: str = "lexical",
) -> list[dict[str, Any]]:
    """Retrieve document chunks using vector, BM25 or hybrid search.

    Hybrid search retrieves a deeper candidate list from both sources,
    fuses the rankings with Reciprocal Rank Fusion and, when requested,
    reranks the fused candidates before returning the top ``top_k``.
    """

    query = query.strip()

    if not query:
        raise ValueError("Search query cannot be empty.")

    if retrieval_mode not in RETRIEVAL_MODES:
        raise ValueError(
            f"Unsupported retrieval mode: {retrieval_mode}"
        )

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    if candidate_k is not None and candidate_k < top_k:
        raise ValueError("candidate_k cannot be smaller than top_k.")

    if vector_weight < 0 or bm25_weight < 0:
        raise ValueError("Retrieval weights cannot be negative.")

    if retrieval_mode == "hybrid" and (
        vector_weight == 0 and bm25_weight == 0
    ):
        raise ValueError("At least one retrieval weight must be positive.")

    if rerank_strategy not in RERANK_STRATEGIES:
        raise ValueError(
            f"Unsupported rerank strategy: {rerank_strategy}"
        )

    candidate_k = candidate_k or max(
        top_k * DEFAULT_CANDIDATE_MULTIPLIER,
        top_k,
    )

    candidate_k = min(candidate_k, MAX_CANDIDATE_K)

    vector_results: list[dict[str, Any]] = []
    bm25_results: list[dict[str, Any]] = []

    if retrieval_mode in {"vector", "hybrid"}:

        vector_results = _with_source_rank(
            vector_search(
                query=query,
                top_k=candidate_k,
                document_id=document_id,
                document_type=document_type,
                owner_id=owner_id,
            ),
            source="vector",
        )

    if retrieval_mode in {"bm25", "hybrid"}:

        index = get_bm25_index()

        if index.size == 0:
            raise ValueError("No indexed documents available.")

        bm25_results = index.search(
            query=query,
            top_k=candidate_k,
            document_id=document_id,
            document_type=document_type,
            owner_id=owner_id,
        )

    if retrieval_mode == "hybrid":

        candidates = reciprocal_rank_fusion(
            {
                "vector": vector_results,
                "bm25": bm25_results,
            },
            k=rrf_k,
            weights={
                "vector": vector_weight,
                "bm25": bm25_weight,
            },
        )

    elif retrieval_mode == "vector":

        candidates = vector_results

    else:

        candidates = bm25_results

    if not candidates:
        return []

    strategy_used: str | None = None

    if rerank:

        candidates, strategy_used = rerank_chunks(
            query=query,
            chunks=candidates,
            top_n=top_k,
            strategy=rerank_strategy,
        )

    results = []

    for final_rank, candidate in enumerate(
        candidates[:top_k],
        start=1,
    ):

        result = dict(candidate)

        result["retrieval_mode"] = retrieval_mode

        result["final_rank"] = final_rank

        result["reranked"] = bool(rerank) and strategy_used not in {
            None,
            "none",
        }

        result["rerank_strategy"] = strategy_used

        if retrieval_mode == "hybrid":
            result.setdefault(
                "rrf_score",
                round(1.0 / (rrf_k + final_rank), 6),
            )
        else:
            result["rrf_score"] = None

        result.setdefault("retrieval_sources", [retrieval_mode])

        results.append(result)

    return results
