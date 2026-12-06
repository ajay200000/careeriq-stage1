"""Candidate reranking for retrieved document chunks.

Two strategies are supported:

* ``lexical`` uses deterministic query-term coverage and phrase matching.
  It requires no model download and is the safe default.
* ``cross_encoder`` uses a sentence-transformers CrossEncoder. It is
  opt-in because the model must be downloaded on first use; if the model
  cannot be loaded the reranker falls back to ``lexical``.
"""

import math
import os
from functools import lru_cache
from typing import Any

from app.rag.text import term_coverage, tokenize

RERANK_STRATEGIES = ("lexical", "cross_encoder", "none")

CROSS_ENCODER_MODEL = os.getenv(
    "CAREERIQ_RERANKER_MODEL",
    "cross-encoder/ms-marco-MiniLM-L-6-v2",
)


def lexical_relevance(query: str, text: str) -> float:
    """Score how well a chunk matches the query using lexical signals.

    The score combines normalised query-term coverage with a phrase
    bonus. It is deterministic, fast and works without a model download.
    """

    coverage = term_coverage([query], text)

    query_phrase = " ".join(tokenize(query))
    text_phrase = " ".join(tokenize(text))

    phrase_bonus = 1.0 if query_phrase and query_phrase in text_phrase else 0.0

    return round((0.75 * coverage) + (0.25 * phrase_bonus), 4)


@lru_cache(maxsize=1)
def get_cross_encoder():
    """Load the optional CrossEncoder model once."""

    from sentence_transformers import CrossEncoder

    return CrossEncoder(
        CROSS_ENCODER_MODEL,
        device="cpu",
    )


def _cross_encoder_scores(
    query: str,
    texts: list[str],
) -> list[float]:
    """Return normalised CrossEncoder relevance scores."""

    model = get_cross_encoder()

    raw_scores = model.predict(
        [[query, text] for text in texts],
        show_progress_bar=False,
    )

    return [
        1.0 / (1.0 + math.exp(-float(score)))
        for score in raw_scores
    ]


def rerank_chunks(
    query: str,
    chunks: list[dict[str, Any]],
    top_n: int | None = None,
    strategy: str = "lexical",
) -> tuple[list[dict[str, Any]], str]:
    """Reorder candidate chunks and return the strategy actually used."""

    if strategy not in RERANK_STRATEGIES:
        raise ValueError(f"Unknown rerank strategy: {strategy}")

    if not chunks:
        return [], "none" if strategy == "none" else strategy

    if strategy == "none":
        return list(chunks), "none"

    used_strategy = strategy

    if strategy == "cross_encoder":

        try:

            scores = _cross_encoder_scores(
                query,
                [chunk.get("text", "") for chunk in chunks],
            )

        except (ImportError, OSError, RuntimeError, TypeError, ValueError):
            # Model download/loading is optional infrastructure. Falling
            # back keeps retrieval available in offline environments.
            scores = [
                lexical_relevance(query, chunk.get("text", ""))
                for chunk in chunks
            ]

            used_strategy = "lexical_fallback"

    else:

        scores = [
            lexical_relevance(query, chunk.get("text", ""))
            for chunk in chunks
        ]

    scored: list[tuple[float, float, str, dict[str, Any]]] = []

    for chunk, score in zip(chunks, scores, strict=True):

        prior_score = float(chunk.get("rrf_score") or 0.0)

        scored.append(
            (
                float(score),
                prior_score,
                str(chunk.get("chunk_id", "")),
                chunk,
            )
        )

    scored.sort(key=lambda item: (-item[0], -item[1], item[2]))

    limit = len(scored) if top_n is None else max(0, top_n)

    results = []

    for score, _prior, _chunk_id, chunk in scored[:limit]:

        result = dict(chunk)

        result["rerank_score"] = round(score, 4)

        results.append(result)

    return results, used_strategy
