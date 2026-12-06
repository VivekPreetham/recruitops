from typing import Literal

from pydantic import BaseModel, Field

Rating = Literal["strong", "adequate", "weak", "none"]
SkillStatus = Literal["matched", "missing", "partial"]
Recommendation = Literal["Strong Match", "Match", "Weak Match", "Needs Review"]
Confidence = Literal["high", "medium", "low"]


class EvidenceItem(BaseModel):
    claim: str = Field(description="Short finding.")
    evidence: str = Field(description="Quote or paraphrase from the redacted resume or JD.")


class ResumeAnalysis(BaseModel):
    completeness: Rating = Field(description="How complete the resume is for this job.")
    career_progression: Rating
    project_alignment: Rating
    evidence: list[EvidenceItem] = Field(default_factory=list)


class SkillItem(BaseModel):
    skill: str
    status: SkillStatus
    evidence: str = Field(description="Why this skill is matched, missing, or partial. No percentages.")


class SkillsAnalysis(BaseModel):
    items: list[SkillItem] = Field(default_factory=list)


class ExperienceAnalysis(BaseModel):
    overall: Rating = Field(description="Overall experience fit. Used later by code scoring.")
    responsibilities: Rating = Field(description="Fit to listed job responsibilities.")
    role_relevance: Rating
    industry_relevance: Rating
    evidence: list[EvidenceItem] = Field(default_factory=list)


class EducationAnalysis(BaseModel):
    overall: Rating = Field(description="Overall education fit. Used later by code scoring.")
    degree_fit: Rating
    field_fit: Rating
    evidence: list[EvidenceItem] = Field(default_factory=list)


class EvaluationResult(BaseModel):
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    missing_requirements: list[str] = Field(default_factory=list)
    recommendation: Recommendation
    confidence: Confidence
