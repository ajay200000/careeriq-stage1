import logging
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app import database
from app.rag.answer_service import answer_question
from app.rag.embeddings import (
    MODEL_NAME,
    get_embedding_dimension,
)
from app.rag.hybrid import hybrid_search
from app.rag.llm import (
    LLMGenerationError,
    LLMUnavailableError,
)
from app.rag.pipeline import index_document as run_indexing
from app.rag.vector_store import (
    COLLECTION_NAME,
    count_chunks,
)
from app.security.dependencies import CurrentUser

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/rag",
    tags=["RAG"],
)

RetrievalMode = Literal["vector", "bm25", "hybrid"]

RerankStrategy = Literal["lexical", "cross_encoder", "none"]

DocumentType = Literal["resume", "job_description"]


class IndexResponse(BaseModel):
    document_id: str
    filename: str
    document_type: str
    chunk_count: int
    embedding_model: str
    embedding_dimension: int
    status: str


class SearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=1000)

    top_k: int = Field(default=5, ge=1, le=20)

    document_id: str | None = None

    document_type: DocumentType | None = None

    retrieval_mode: RetrievalMode = "hybrid"

    candidate_k: int | None = Field(default=None, ge=1, le=100)

    rrf_k: int = Field(default=60, ge=1, le=1000)

    vector_weight: float = Field(default=1.0, ge=0, le=10)

    bm25_weight: float = Field(default=1.0, ge=0, le=10)

    rerank: bool = False

    rerank_strategy: RerankStrategy = "lexical"


class SearchResult(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    document_type: str
    chunk_index: int
    page_number: int | None = None
    text: str
    cosine_distance: float | None = None
    cosine_similarity: float | None = None
    bm25_score: float | None = None
    rrf_score: float | None = None
    rerank_score: float | None = None
    vector_rank: int | None = None
    bm25_rank: int | None = None
    final_rank: int | None = None
    retrieval_mode: str | None = None
    retrieval_sources: list[str] = Field(default_factory=list)
    reranked: bool = False
    rerank_strategy: str | None = None


class SearchResponse(BaseModel):
    query: str
    retrieval_mode: str
    reranked: bool
    total_results: int
    results: list[SearchResult]


class RetrievalSummary(BaseModel):
    mode: str
    reranked: bool
    rerank_strategy: str | None = None


class AskRequest(BaseModel):
    query: str = Field(min_length=3, max_length=1000)

    top_k: int = Field(default=5, ge=1, le=10)

    document_id: str | None = None

    document_type: DocumentType | None = None

    retrieval_mode: RetrievalMode = "hybrid"

    candidate_k: int | None = Field(default=None, ge=1, le=100)

    rrf_k: int = Field(default=60, ge=1, le=1000)

    vector_weight: float = Field(default=1.0, ge=0, le=10)

    bm25_weight: float = Field(default=1.0, ge=0, le=10)

    rerank: bool = False

    rerank_strategy: RerankStrategy = "lexical"


class CitationResponse(BaseModel):
    source_id: str
    document_id: str
    filename: str
    document_type: str
    page_number: int | None = None
    chunk_index: int
    excerpt: str


class AskResponse(BaseModel):
    answer: str
    insufficient_evidence: bool
    citations: list[CitationResponse]
    retrieved_count: int
    model: str
    retrieval: RetrievalSummary


def _raise_retrieval_error(exc: ValueError):

    if "No indexed documents" in str(exc):

        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    raise HTTPException(
        status_code=422,
        detail=str(exc),
    ) from exc


@router.post(
    "/index/{document_id}",
    response_model=IndexResponse,
)
def index_document_endpoint(
    document_id: str,
    current_user: CurrentUser,
):
    """Index an existing uploaded document."""

    try:

        document = database.get_document(
            document_id,
            owner_id=current_user["id"],
        )

        if document is None:
            raise LookupError("Document not found.")

        return run_indexing(document_id)

    except LookupError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except ValueError as exc:

        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except Exception as exc:

        logger.exception(
            "Document indexing failed: %s",
            document_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Document indexing failed.",
        ) from exc


@router.post(
    "/search",
    response_model=SearchResponse,
)
def search_endpoint(
    payload: SearchRequest,
    current_user: CurrentUser,
):
    """Search document chunks with vector, BM25 or hybrid retrieval."""

    if not payload.query.strip():

        raise HTTPException(
            status_code=422,
            detail="Search query cannot be empty.",
        )

    try:

        if payload.document_id and not database.get_document(
            payload.document_id,
            owner_id=current_user["id"],
        ):

            raise LookupError("Document not found.")

        results = hybrid_search(
            query=payload.query,
            top_k=payload.top_k,
            document_id=payload.document_id,
            document_type=payload.document_type,
            owner_id=current_user["id"],
            retrieval_mode=payload.retrieval_mode,
            candidate_k=payload.candidate_k,
            rrf_k=payload.rrf_k,
            vector_weight=payload.vector_weight,
            bm25_weight=payload.bm25_weight,
            rerank=payload.rerank,
            rerank_strategy=payload.rerank_strategy,
        )

        return {
            "query": payload.query,
            "retrieval_mode": payload.retrieval_mode,
            "reranked": bool(results and results[0].get("reranked")),
            "total_results": len(results),
            "results": results,
        }

    except LookupError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except ValueError as exc:

        _raise_retrieval_error(exc)

    except Exception as exc:

        logger.exception("RAG retrieval failed.")

        raise HTTPException(
            status_code=500,
            detail="Document retrieval failed.",
        ) from exc


@router.get("/stats")
def get_rag_stats(current_user: CurrentUser):
    """Return vector store statistics for the authenticated user."""

    return {
        "collection": COLLECTION_NAME,
        "total_chunks": count_chunks(current_user["id"]),
        "embedding_model": MODEL_NAME,
        "embedding_dimension": get_embedding_dimension(),
    }


@router.post(
    "/ask",
    response_model=AskResponse,
)
def ask_career_question(
    payload: AskRequest,
    current_user: CurrentUser,
):
    """Retrieve document context and generate an evidence-grounded answer."""

    try:

        if payload.document_id and not database.get_document(
            payload.document_id,
            owner_id=current_user["id"],
        ):

            raise LookupError("Document not found.")

        result = answer_question(
            query=payload.query,
            top_k=payload.top_k,
            document_id=payload.document_id,
            document_type=payload.document_type,
            owner_id=current_user["id"],
            retrieval_mode=payload.retrieval_mode,
            candidate_k=payload.candidate_k,
            rrf_k=payload.rrf_k,
            vector_weight=payload.vector_weight,
            bm25_weight=payload.bm25_weight,
            rerank=payload.rerank,
            rerank_strategy=payload.rerank_strategy,
        )

        return result

    except LookupError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except ValueError as exc:

        _raise_retrieval_error(exc)

    except LLMUnavailableError as exc:

        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    except LLMGenerationError as exc:

        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc

    except Exception as exc:

        logger.exception(
            "Career assistant generation failed.",
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to generate an answer.",
        ) from exc
