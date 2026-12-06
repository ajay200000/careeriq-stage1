
import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import database
from app.career.analysis_service import (
    analyze_resume_against_job,
)
from app.career.profile_extractor import (
    get_or_extract_profile,
)
from app.rag.llm import (
    LLMGenerationError,
    LLMUnavailableError,
)
from app.security.dependencies import CurrentUser

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/career",
    tags=["Career Intelligence"]
)


class CareerMatchRequest(BaseModel):

    resume_document_id: str

    job_document_id: str

    force_reextract: bool = False


@router.post("/extract/{document_id}")
def extract_document_profile(
    document_id: str,
    current_user: CurrentUser,
    force: bool = False,
):
    """Extract a structured resume or JD profile."""

    try:

        return get_or_extract_profile(
            document_id=document_id,
            owner_id=current_user["id"],
            force=force,
        )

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

    except LLMUnavailableError as exc:

        raise HTTPException(
            status_code=503,
            detail=str(exc)
        ) from exc

    except LLMGenerationError as exc:

        raise HTTPException(
            status_code=502,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        logger.exception(
            "Profile extraction failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Profile extraction failed."
        ) from exc


@router.post("/match")
def match_resume_to_job(
    payload: CareerMatchRequest,
    current_user: CurrentUser,
):
    """Analyze a resume against one job description."""

    try:

        return analyze_resume_against_job(
            resume_document_id=payload.resume_document_id,
            job_document_id=payload.job_document_id,
            owner_id=current_user["id"],
            force_reextract=payload.force_reextract,
        )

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

    except LLMUnavailableError as exc:

        raise HTTPException(
            status_code=503,
            detail=str(exc)
        ) from exc

    except LLMGenerationError as exc:

        raise HTTPException(
            status_code=502,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        logger.exception(
            "Career analysis failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Career analysis failed."
        ) from exc


@router.get("/analyses/{analysis_id}")
def get_career_analysis(
    analysis_id: str,
    current_user: CurrentUser,
):
    """Retrieve a previously saved analysis."""

    analysis = database.get_career_analysis(
        analysis_id,
        owner_id=current_user["id"],
    )

    if analysis is None:

        raise HTTPException(
            status_code=404,
            detail="Career analysis not found."
        )

    return analysis["result_json"]
