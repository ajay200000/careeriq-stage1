
from app.career.skill_normalizer import normalize_skill


def compare_skills(
    resume_profile: dict,
    job_profile: dict,
) -> dict:
    """
    Match resume skills against job requirements
    using normalized exact skill names.
    """

    candidate_skills = {}

    for skill in resume_profile.get("skills", []):

        canonical = normalize_skill(skill["name"])

        if canonical and canonical not in candidate_skills:
            candidate_skills[canonical] = skill

    job_skills = job_profile.get("skills", [])

    results = []

    weighted_total = 0
    weighted_matched = 0

    required_total = 0
    required_matched = 0

    preferred_total = 0
    preferred_matched = 0

    for requirement in job_skills:

        name = requirement["name"]

        importance = requirement.get(
            "importance",
            "unspecified"
        )

        canonical = normalize_skill(name)

        candidate_evidence = candidate_skills.get(
            canonical
        )

        matched = candidate_evidence is not None

        # Required skills have twice the weight.
        weight = (
            2 if importance == "required" else 1
        )

        weighted_total += weight

        if matched:
            weighted_matched += weight

        if importance == "required":

            required_total += 1

            if matched:
                required_matched += 1

        elif importance == "preferred":

            preferred_total += 1

            if matched:
                preferred_matched += 1

        results.append({
            "skill": name,
            "normalized_skill": canonical,
            "importance": importance,
            "matched": matched,
            "candidate_evidence": (
                candidate_evidence["evidence"]
                if candidate_evidence
                else None
            ),
            "job_evidence": requirement["evidence"],
            "weight": weight,
        })

    skill_score = None

    if weighted_total:

        skill_score = round(
            weighted_matched / weighted_total * 100,
            2
        )

    required_coverage = None

    if required_total:

        required_coverage = round(
            required_matched / required_total * 100,
            2
        )

    preferred_coverage = None

    if preferred_total:

        preferred_coverage = round(
            preferred_matched / preferred_total * 100,
            2
        )

    return {
        "skill_score": skill_score,

        "required_skill_coverage": required_coverage,

        "preferred_skill_coverage": preferred_coverage,

        "total_job_skills": len(job_skills),

        "matched_skill_count": sum(
            1 for item in results
            if item["matched"]
        ),

        "missing_required_skills": [
            item["skill"]
            for item in results
            if (
                item["importance"] == "required"
                and not item["matched"]
            )
        ],

        "missing_preferred_skills": [
            item["skill"]
            for item in results
            if (
                item["importance"] == "preferred"
                and not item["matched"]
            )
        ],

        "skill_details": results,
    }


def calculate_experience_score(
    candidate_years: float | None,
    required_years: float | None,
) -> float | None:
    """
    Evaluate experience only when both values
    are explicitly available.
    """

    if candidate_years is None:
        return None

    if required_years is None:
        return None

    if required_years <= 0:
        return 100.0

    score = min(
        candidate_years / required_years,
        1.0
    ) * 100

    return round(score, 2)


def calculate_overall_score(
    skill_score: float | None,
    experience_score: float | None,
) -> dict:
    """
    Use an 80:20 skill/experience formula
    when both components are available.

    Otherwise report the available component
    without pretending the missing data is zero.
    """

    if (
        skill_score is not None
        and experience_score is not None
    ):

        overall = (
            0.8 * skill_score
            + 0.2 * experience_score
        )

        return {
            "overall_fit_score": round(overall, 2),
            "score_status": "complete",
            "score_method": (
                "80% skill score + 20% experience score"
            ),
        }

    if skill_score is not None:

        return {
            "overall_fit_score": skill_score,
            "score_status": "partial",
            "score_method": (
                "Skill score only; experience "
                "could not be assessed."
            ),
        }

    if experience_score is not None:

        return {
            "overall_fit_score": experience_score,
            "score_status": "partial",
            "score_method": (
                "Experience score only; skill "
                "data could not be assessed."
            ),
        }

    return {
        "overall_fit_score": None,
        "score_status": "unavailable",
        "score_method": (
            "Insufficient structured information "
            "to calculate a score."
        ),
    }
