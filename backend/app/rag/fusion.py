"""Rank fusion utilities for hybrid retrieval."""

from typing import Any


def reciprocal_rank_fusion(
    ranked_lists: dict[str, list[dict[str, Any]]],
    k: int = 60,
    weights: dict[str, float] | None = None,
    id_key: str = "chunk_id",
) -> list[dict[str, Any]]:
    """Fuse multiple ranked result lists using Reciprocal Rank Fusion.

    Each source contributes ``weight / (k + rank)`` for every chunk it
    retrieves, where ``rank`` is 1-based. Results are deduplicated by
    ``id_key`` and returned in descending fused-score order.

    RRF is rank-based, so vector cosine distances and BM25 scores do not
    need to share a common scale.
    """

    if k < 1:
        raise ValueError("RRF k must be at least 1.")

    weights = weights or {}

    if any(weight < 0 for weight in weights.values()):
        raise ValueError("RRF weights cannot be negative.")

    fused: dict[str, dict[str, Any]] = {}

    for source, results in ranked_lists.items():

        weight = weights.get(source, 1.0)

        if weight == 0:
            continue

        seen: set[str] = set()

        for rank, result in enumerate(results, start=1):

            chunk_id = result.get(id_key)

            if not chunk_id or chunk_id in seen:
                continue

            seen.add(chunk_id)

            entry = fused.setdefault(
                chunk_id,
                {
                    "chunk_id": chunk_id,
                    "rrf_score": 0.0,
                    "source_ranks": {},
                    "retrieval_sources": [],
                },
            )

            entry["rrf_score"] += weight / (k + rank)

            entry["source_ranks"][source] = rank

            entry["retrieval_sources"].append(source)

            # Preserve the richest available metadata for the chunk.
            for key, value in result.items():

                if key in {"rrf_score", "source_ranks", "retrieval_sources"}:
                    continue

                if key not in entry or entry[key] is None:
                    entry[key] = value

    for entry in fused.values():

        entry["rrf_score"] = round(entry["rrf_score"], 6)

        entry["retrieval_sources"] = sorted(entry["retrieval_sources"])

    return sorted(
        fused.values(),
        key=lambda entry: (-entry["rrf_score"], entry["chunk_id"]),
    )
