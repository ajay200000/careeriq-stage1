
from app import database
from app.rag.bm25 import invalidate_bm25_index
from app.rag.chunker import chunk_document
from app.rag.embeddings import (
    MODEL_NAME,
    embed_texts,
    get_embedding_model,
)
from app.rag.vector_store import get_collection


def index_document(document_id: str) -> dict:
    """
    Load an uploaded document, split it into chunks,
    generate embeddings and store them in ChromaDB.
    """

    # 1. Fetch document from SQLite
    document = database.get_document(document_id)

    if not document:
        raise LookupError("Document not found.")

    extracted_text = document["extracted_text"]

    if not extracted_text.strip():
        raise ValueError("Document has no extracted text.")

    # 2. Token-aware chunking
    model = get_embedding_model()

    chunks = chunk_document(
        text=extracted_text,
        tokenizer=model.tokenizer,
        chunk_size=180,
        overlap=30,
    )

    if not chunks:
        raise ValueError("No chunks generated.")

    # 3. Generate embeddings
    chunk_texts = [
        chunk["text"]
        for chunk in chunks
    ]

    embeddings = embed_texts(chunk_texts)

    # 4. Prepare vector records
    chunk_ids = []

    metadatas = []

    for chunk in chunks:

        chunk_id = (
            f"{document_id}:{chunk['chunk_index']}"
        )

        metadata = {
            "document_id": document_id,
            "owner_id": document.get("owner_id", "legacy"),
            "filename": document["filename"],
            "document_type": document["document_type"],
            "chunk_index": int(chunk["chunk_index"]),
            "embedding_model": MODEL_NAME,
        }

        if chunk["page_number"] is not None:
            metadata["page_number"] = int(
                chunk["page_number"]
            )

        chunk_ids.append(chunk_id)

        metadatas.append(metadata)

    # 5. Store in ChromaDB
    collection = get_collection()

    # Get previous chunks so that re-indexing
    # can remove outdated chunks.
    existing = collection.get(
        where={"document_id": document_id},
        include=["metadatas"],
    )

    existing_ids = set(existing["ids"])

    collection.upsert(
        ids=chunk_ids,
        documents=chunk_texts,
        embeddings=embeddings,
        metadatas=metadatas,
    )

    # Delete old chunks if the document was re-indexed
    current_ids = set(chunk_ids)

    stale_ids = list(
        existing_ids - current_ids
    )

    if stale_ids:
        collection.delete(ids=stale_ids)

    # The BM25 index is built from the collection and must be rebuilt
    # after chunks are added, updated or removed.
    invalidate_bm25_index()

    return {
        "document_id": document_id,
        "filename": document["filename"],
        "document_type": document["document_type"],
        "chunk_count": len(chunks),
        "embedding_model": MODEL_NAME,
        "embedding_dimension": len(embeddings[0]),
        "status": "indexed",
    }


def search_documents(
    query: str,
    top_k: int = 5,
    document_id: str | None = None,
    document_type: str | None = None,
    owner_id: str | None = None,
) -> list[dict]:
    """
    Retrieve semantically similar document chunks
    using ChromaDB cosine distance.
    """

    query = query.strip()

    if not query:
        raise ValueError("Search query cannot be empty.")

    collection = get_collection()

    total_chunks = collection.count()

    if total_chunks == 0:
        raise ValueError(
            "No indexed documents available."
        )

    # 1. Generate query embedding
    query_embedding = embed_texts([query])[0]

    # 2. Build metadata filters
    conditions = []

    if owner_id:
        conditions.append({
            "owner_id": owner_id
        })

    if document_id:
        conditions.append({
            "document_id": document_id
        })

    if document_type:
        conditions.append({
            "document_type": document_type
        })

    where = None

    if len(conditions) == 1:
        where = conditions[0]

    elif len(conditions) > 1:
        where = {
            "$and": conditions
        }

    # 3. Retrieve nearest chunks
    search_arguments = {
        "query_embeddings": [query_embedding],
        "n_results": min(top_k, total_chunks),
        "include": [
            "documents",
            "metadatas",
            "distances",
        ],
    }

    if where is not None:
        search_arguments["where"] = where

    results = collection.query(**search_arguments)

    # 4. Format retrieval results
    retrieved_chunks = []

    ids = results["ids"][0]
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    for index, chunk_id in enumerate(ids):

        metadata = metadatas[index]

        distance = float(distances[index])

        similarity = 1.0 - distance

        retrieved_chunks.append({

            "chunk_id": chunk_id,

            "document_id": metadata["document_id"],

            "filename": metadata["filename"],

            "document_type": metadata["document_type"],

            "owner_id": metadata.get("owner_id", "legacy"),

            "chunk_index": metadata["chunk_index"],

            "page_number": metadata.get("page_number"),

            "text": documents[index],

            "cosine_distance": round(distance, 4),

            "cosine_similarity": round(similarity, 4),

        })

    return retrieved_chunks
