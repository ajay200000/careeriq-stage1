import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.rag.evaluation import (
    EvalQuery,
    RetrievalConfig,
    default_dataset,
    evaluate_retrieval,
)
from app.rag.llm import (
    LLMGenerationError,
    LLMUnavailableError,
)
from app.security.dependencies import CurrentUser

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/rag",
    tags=["RAG Evaluation"],
)


class EvaluationQueryRequest(BaseModel):
    id: str | None = None

    query: str = Field(min_length=3, max_length=1000)

    relevant_terms: list[str] = Field(default_factory=list)

    relevant_chunk_ids: list[str] = Field(default_factory=list)

    document_type: str | None = None

    expected_insufficient: bool | None = None

    match_all: bool = False


class EvaluationConfigRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    retrieval_mode: str = "hybrid"

    rerank: bool = False

    rerank_strategy: str = "lexical"

    vector_weight: float = Field(default=1.0, ge=0, le=10)

    bm25_weight: float = Field(default=1.0, ge=0, le=10)

    rrf_k: int = Field(default=60, ge=1, le=1000)


class EvaluateRequest(BaseModel):
    queries: list[EvaluationQueryRequest] | None = None

    top_k: int = Field(default=5, ge=1, le=20)

    configs: list[EvaluationConfigRequest] | None = None

    include_answers: bool = False


@router.get("/evaluation/dataset")
def get_evaluation_dataset():
    """Return the bundled retrieval evaluation dataset."""

    queries = default_dataset()

    return {
        "version": 1,
        "query_count": len(queries),
        "queries": [query.to_dict() for query in queries],
    }


@router.post("/evaluate")
def evaluate_retrieval_endpoint(
    payload: EvaluateRequest,
    current_user: CurrentUser,
):
    """Evaluate retrieval configurations and optional answer quality."""

    try:

        if payload.queries:

            queries = [
                EvalQuery(
                    id=query.id or f"Q{position}",
                    query=query.query,
                    relevant_terms=tuple(query.relevant_terms),
                    relevant_chunk_ids=tuple(query.relevant_chunk_ids),
                    document_type=query.document_type,
                    expected_insufficient=query.expected_insufficient,
                    match_all=query.match_all,
                )
                for position, query in enumerate(payload.queries, start=1)
            ]

        else:

            queries = default_dataset()

        configs = (
            [
                RetrievalConfig(
                    name=config.name,
                    retrieval_mode=config.retrieval_mode,
                    rerank=config.rerank,
                    rerank_strategy=config.rerank_strategy,
                    vector_weight=config.vector_weight,
                    bm25_weight=config.bm25_weight,
                    rrf_k=config.rrf_k,
                )
                for config in payload.configs
            ]
            if payload.configs
            else None
        )

        return evaluate_retrieval(
            queries=queries,
            top_k=payload.top_k,
            configs=configs,
            include_answers=payload.include_answers,
            owner_id=current_user["id"],
        )

    except (TypeError, ValueError) as exc:

        if "No indexed documents" in str(exc):

            raise HTTPException(
                status_code=409,
                detail=str(exc),
            ) from exc

        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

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

        logger.exception("RAG evaluation failed.")

        raise HTTPException(
            status_code=500,
            detail="RAG evaluation failed.",
        ) from exc
