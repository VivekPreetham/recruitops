import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    dimension: str
    claim: str
    evidence_text: str
    source_ref: str | None = None
    impact: str | None = None


class EvaluationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    application_id: uuid.UUID
    requirements_version: int
    scoring_config_version: str
    llm_output: dict
    score_breakdown: dict
    final_score: float
    recommendation: str
    outcome: str
    model: str | None = None
    is_replay: bool
    evidence: list[EvidenceOut] = Field(default_factory=list)
    created_at: datetime
