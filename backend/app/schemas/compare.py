import uuid
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.rankings import RankingRow


class CompareRequest(BaseModel):
    application_ids: list[uuid.UUID] = Field(min_length=2, max_length=5)

    @field_validator("application_ids")
    @classmethod
    def unique_ids(cls, v: list[uuid.UUID]) -> list[uuid.UUID]:
        if len(set(v)) != len(v):
            raise ValueError("application_ids must be unique")
        return v


class CompareCandidate(RankingRow):
    score_breakdown: dict
    dimensions: dict[str, float]


class DimensionDelta(BaseModel):
    dimension: str
    scores: dict[str, float]
    spread: float


class CompareExplanation(BaseModel):
    summary: str = Field(description="Why these candidates differ. Do not invent scores.")
    notes: list[str] = Field(default_factory=list, description="Per-dimension comments using provided deltas only.")


class CompareOut(BaseModel):
    job_id: uuid.UUID
    candidates: list[CompareCandidate]
    deltas: list[DimensionDelta]
    explanation: CompareExplanation
    source: Literal["code_deltas_plus_llm"] = "code_deltas_plus_llm"
