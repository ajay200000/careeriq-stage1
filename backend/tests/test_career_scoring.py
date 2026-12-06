
from app.career.skill_normalizer import normalize_skill

from app.career.scoring import (
    compare_skills,
    calculate_experience_score,
    calculate_overall_score,
)


def test_skill_normalization():

    assert normalize_skill("Lang Chain") == "langchain"

    assert normalize_skill("Fast API") == "fastapi"

    assert normalize_skill("React.js") == "react"

    assert normalize_skill("Postgres") == "postgresql"


def test_skill_matching():

    resume = {
        "skills": [
            {
                "name": "Python",
                "evidence": "Developed applications using Python."
            },
            {
                "name": "FastAPI",
                "evidence": "Built APIs using FastAPI."
            }
        ]
    }

    job = {
        "skills": [
            {
                "name": "Python",
                "importance": "required",
                "evidence": "Python required."
            },
            {
                "name": "Fast API",
                "importance": "required",
                "evidence": "FastAPI experience required."
            },
            {
                "name": "LangGraph",
                "importance": "preferred",
                "evidence": "LangGraph preferred."
            }
        ]
    }

    result = compare_skills(
        resume_profile=resume,
        job_profile=job,
    )

    assert result["matched_skill_count"] == 2

    assert result["skill_score"] == 80.0

    assert result["required_skill_coverage"] == 100.0

    assert result["missing_preferred_skills"] == [
        "LangGraph"
    ]


def test_experience_score():

    score = calculate_experience_score(
        candidate_years=2,
        required_years=3,
    )

    assert score == 66.67


def test_missing_experience_score():

    score = calculate_experience_score(
        candidate_years=None,
        required_years=3,
    )

    assert score is None


def test_overall_score_with_experience():

    result = calculate_overall_score(
        skill_score=80,
        experience_score=60,
    )

    assert result["overall_fit_score"] == 76.0

    assert result["score_status"] == "complete"


def test_overall_score_without_experience():

    result = calculate_overall_score(
        skill_score=80,
        experience_score=None,
    )

    assert result["overall_fit_score"] == 80.0

    assert result["score_status"] == "partial"

