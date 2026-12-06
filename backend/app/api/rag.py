
import logging
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.rag.embeddings import (
    MODEL_NAME,
    get_embedding_dimension,
)

from app.rag.pipeline import (
    index_document as run_indexing,
    search_documents,
)

from app.rag.vector_store import (
    COLLECTION_NAME,
    get_collection,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/rag",
    tags=["RAG"]
)


class IndexResponse(BaseModel):
    document_id: str
    filename: str
    document_type: str
    chunk_count: int
    embedding_model: str
    embedding_dimension: int
    status: str


class SearchRequest(BaseModel):
    query: str = Field(
        min_length=3,
        max_length=1000
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=20
    )

    document_id: str | None = None

    document_type: Literal[
        "resume",
        "job_description"
    ] | None = None


class SearchResult(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    document_type: str
    chunk_index: int
    page_number: int | None = None
    text: str
    cosine_distance: float
    cosine_similarity: float


class SearchResponse(BaseModel):
    query: str
    total_results: int
    results: list[SearchResult]


@router.post(
    "/index/{document_id}",
    response_model=IndexResponse
)
def index_document_endpoint(document_id: str):
    """Index an existing uploaded document."""

    try:

        return run_indexing(document_id)

    except LookupError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc)
        ) from exc

    except ValueError as exc:

        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        logger.exception(
            "Document indexing failed: %s",
            document_id
        )

        raise HTTPException(
            status_code=500,
            detail="Document indexing failed."
        ) from exc


@router.post(
    "/search",
    response_model=SearchResponse
)
def search_endpoint(payload: SearchRequest):
    """Search relevant document chunks."""

    if not payload.query.strip():

        raise HTTPException(
            status_code=422,
            detail="Search query cannot be empty."
        )

    try:

        results = search_documents(
            query=payload.query,
            top_k=payload.top_k,
            document_id=payload.document_id,
            document_type=payload.document_type,
        )

        return {
            "query": payload.query,
            "total_results": len(results),
            "results": results,
        }

    except ValueError as exc:

        if "No indexed documents" in str(exc):

            raise HTTPException(
                status_code=409,
                detail=str(exc)
            ) from exc

        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        logger.exception("RAG retrieval failed.")

        raise HTTPException(
            status_code=500,
            detail="Document retrieval failed."
        ) from exc


@router.get("/stats")
def get_rag_stats():
    """Return vector store statistics."""

    collection = get_collection()

    return {
        "collection": COLLECTION_NAME,
        "total_chunks": collection.count(),
        "embedding_model": MODEL_NAME,
        "embedding_dimension": get_embedding_dimension(),
    }
