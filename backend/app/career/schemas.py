
from typing import Literal

from pydantic import BaseModel, Field


class SkillEvidence(BaseModel):
    name: str = Field(min_length=1)
    evidence: str = Field(min_length=1)


class ExperienceEvidence(BaseModel):
    role: str
    company: str | None = None
    duration: str | None = None
    evidence: str


class ResumeProfile(BaseModel):
    full_name: str | None = None

    current_title: str | None = None

    # Only extract explicitly stated total experience.
    total_experience_years: float | None = Field(
        default=None,
        ge=0,
        le=60
    )

    skills: list[SkillEvidence] = Field(
        default_factory=list
    )

    experiences: list[ExperienceEvidence] = Field(
        default_factory=list
    )

    projects: list[SkillEvidence] = Field(
        default_factory=list
    )

    education: list[SkillEvidence] = Field(
        default_factory=list
    )


class JobSkill(BaseModel):
    name: str

    importance: Literal[
        "required",
        "preferred",
        "unspecified"
    ] = "unspecified"

    evidence: str


class JobProfile(BaseModel):
    role_title: str | None = None

    minimum_experience_years: float | None = Field(
        default=None,
        ge=0,
        le=60
    )

    skills: list[JobSkill] = Field(
        default_factory=list
    )

    responsibilities: list[SkillEvidence] = Field(
        default_factory=list
    )

    education_requirements: list[SkillEvidence] = Field(
        default_factory=list
    )
