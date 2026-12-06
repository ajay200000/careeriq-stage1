"""BM25 lexical retrieval over the indexed ChromaDB chunks."""

from functools import lru_cache
from typing import Any

from rank_bm25 import BM25Okapi

from app.rag.text import tokenize
from app.rag.vector_store import get_collection


def _chunk_from_record(
    chunk_id: str,
    text: str,
    metadata: dict[str, Any],
) -> dict[str, Any]:
    """Build a retrieval result from a stored vector record."""

    page_number = metadata.get("page_number")

    return {
        "chunk_id": chunk_id,
        "document_id": metadata["document_id"],
        "owner_id": metadata.get("owner_id", "legacy"),
        "filename": metadata["filename"],
        "document_type": metadata["document_type"],
        "chunk_index": int(metadata["chunk_index"]),
        "page_number": int(page_number) if page_number is not None else None,
        "text": text,
    }


class Bm25Index:
    """In-memory BM25 index for a fixed set of document chunks."""

    def __init__(self, chunks: list[dict[str, Any]]):

        self.chunks = list(chunks)

        self._tokenized_documents = [
            tokenize(chunk.get("text", ""))
            for chunk in self.chunks
        ]

        self._bm25 = (
            BM25Okapi(self._tokenized_documents)
            if any(self._tokenized_documents)
            else None
        )

    @property
    def size(self) -> int:
        return len(self.chunks)

    def search(
        self,
        query: str,
        top_k: int = 5,
        document_id: str | None = None,
        document_type: str | None = None,
        owner_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return chunks ranked by BM25 score.

        Chunks with a zero score are excluded: a lexical index should not
        pretend that an arbitrary chunk is relevant when no query term
        occurs in the corpus.
        """

        query_tokens = tokenize(query)

        if not query_tokens or self._bm25 is None or top_k < 1:
            return []

        scores = self._bm25.get_scores(query_tokens)

        eligible: list[tuple[float, int]] = []

        for index, score in enumerate(scores):

            value = float(score)

            if value <= 0.0:
                continue

            chunk = self.chunks[index]

            if owner_id and chunk.get("owner_id", "legacy") != owner_id:
                continue

            if document_id and chunk.get("document_id") != document_id:
                continue

            if document_type and chunk.get("document_type") != document_type:
                continue

            eligible.append((value, index))

        eligible.sort(key=lambda item: (-item[0], item[1]))

        results: list[dict[str, Any]] = []

        for rank, (score, index) in enumerate(
            eligible[:top_k],
            start=1,
        ):

            result = dict(self.chunks[index])

            result["bm25_score"] = round(score, 4)

            result["bm25_rank"] = rank

            results.append(result)

        return results


def build_index_from_collection() -> Bm25Index:
    """Load every indexed chunk from ChromaDB and build a BM25 index."""

    collection = get_collection()

    records = collection.get(
        include=["documents", "metadatas"],
    )

    chunks = []

    documents = records.get("documents") or []
    metadatas = records.get("metadatas") or []

    for chunk_id, text, metadata in zip(
        records.get("ids", []),
        documents,
        metadatas,
        strict=False,
    ):

        if not text or not metadata:
            continue

        chunks.append(
            _chunk_from_record(
                chunk_id=chunk_id,
                text=text,
                metadata=metadata,
            )
        )

    return Bm25Index(chunks)


@lru_cache(maxsize=1)
def _cached_bm25_index() -> Bm25Index:
    return build_index_from_collection()


def get_bm25_index(refresh: bool = False) -> Bm25Index:
    """Return the cached BM25 index for the current vector collection."""

    if refresh:
        _cached_bm25_index.cache_clear()

    return _cached_bm25_index()


def invalidate_bm25_index() -> None:
    """Drop the cached index after documents are added or re-indexed."""

    _cached_bm25_index.cache_clear()
