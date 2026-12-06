
from datetime import UTC, datetime
from uuid import uuid4

from app import database
from app.career.profile_extractor import (
    get_or_extract_profile,
)
from app.career.scoring import (
    calculate_experience_score,
    calculate_overall_score,
    compare_skills,
)


def analyze_resume_against_job(
    resume_document_id: str,
    job_document_id: str,
    owner_id: str,
    force_reextract: bool = False,
) -> dict:
    """
    Complete career intelligence analysis.
    """

    # 1. Load and validate the original documents.
    resume_document = database.get_document(
        resume_document_id,
        owner_id=owner_id,
    )

    job_document = database.get_document(
        job_document_id,
        owner_id=owner_id,
    )

    if resume_document is None:
        raise LookupError("Resume document not found.")

    if job_document is None:
        raise LookupError("Job description not found.")

    if resume_document["document_type"] != "resume":
        raise ValueError(
            "The first document must be a resume."
        )

    if job_document["document_type"] != "job_description":
        raise ValueError(
            "The second document must be a job description."
        )

    # 2. Extract or reuse structured profiles.
    resume_result = get_or_extract_profile(
        resume_document_id,
        owner_id=owner_id,
        force=force_reextract,
    )

    job_result = get_or_extract_profile(
        job_document_id,
        owner_id=owner_id,
        force=force_reextract,
    )

    resume_profile = resume_result["profile"]

    job_profile = job_result["profile"]

    # 3. Match technical skills.
    skill_comparison = compare_skills(
        resume_profile=resume_profile,
        job_profile=job_profile,
    )

    # 4. Evaluate experience, only when known.
    experience_score = calculate_experience_score(
        candidate_years=resume_profile.get(
            "total_experience_years"
        ),
        required_years=job_profile.get(
            "minimum_experience_years"
        ),
    )

    # 5. Calculate transparent overall score.
    score_summary = calculate_overall_score(
        skill_score=skill_comparison["skill_score"],
        experience_score=experience_score,
    )

    analysis_id = str(uuid4())

    # 6. Create analysis result.
    result = {
        "analysis_id": analysis_id,

        "resume": {
            "document_id": resume_document_id,
            "filename": resume_document["filename"],
            "profile": resume_profile,
            "source_truncated": resume_result[
                "source_truncated"
            ],
        },

        "job_description": {
            "document_id": job_document_id,
            "filename": job_document["filename"],
            "profile": job_profile,
            "source_truncated": job_result[
                "source_truncated"
            ],
        },

        "matching": skill_comparison,

        "experience_analysis": {
            "candidate_years": resume_profile.get(
                "total_experience_years"
            ),
            "required_years": job_profile.get(
                "minimum_experience_years"
            ),
            "experience_score": experience_score,
        },

        **score_summary,

        "model": resume_result["model"],

        "extraction_warnings": [
            warning
            for warning, active in [
                (
                    "Resume text was truncated during extraction.",
                    resume_result["source_truncated"],
                ),
                (
                    "Job description text was truncated during extraction.",
                    job_result["source_truncated"],
                ),
            ]
            if active
        ],

        "created_at": datetime.now(
            UTC
        ).isoformat(),
    }

    # 7. Persist analysis.
    database.save_career_analysis(
        analysis_id=analysis_id,
        resume_document_id=resume_document_id,
        job_document_id=job_document_id,
        result=result,
        owner_id=owner_id,
    )

    return result
