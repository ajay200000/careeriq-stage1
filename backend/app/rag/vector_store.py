
from functools import lru_cache
from pathlib import Path

import chromadb

BACKEND_DIR = Path(__file__).resolve().parents[2]

CHROMA_DIR = BACKEND_DIR / "data" / "chroma"

COLLECTION_NAME = "careeriq_document_chunks_v1"


@lru_cache(maxsize=1)
def get_chroma_client():
    """
    Create a persistent local ChromaDB client.
    """

    CHROMA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    return chromadb.PersistentClient(
        path=str(CHROMA_DIR)
    )


@lru_cache(maxsize=1)
def get_collection():
    """
    Get or create the CareerIQ vector collection.
    """

    client = get_chroma_client()

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={
            "hnsw:space": "cosine"
        },
    )

    return collection


def count_chunks(owner_id: str | None = None) -> int:
    """Count indexed chunks, optionally scoped to one owner."""

    collection = get_collection()

    if owner_id is None:
        return collection.count()

    records = collection.get(
        where={"owner_id": owner_id},
        include=[],
    )

    return len(records.get("ids", []))
