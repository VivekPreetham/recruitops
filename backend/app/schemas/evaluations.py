import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.db.models import ApplicationStatus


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


class DecisionIn(BaseModel):
    action: Literal["advance", "reject", "override_advance", "hire"]
    notes: str | None = None
    override_reason: str | None = None

    @model_validator(mode="after")
    def override_needs_reason(self):
        if self.action == "override_advance" and not (self.override_reason or "").strip():
            raise ValueError("override_advance requires override_reason")
        return self


class DecisionOut(BaseModel):
    application_id: uuid.UUID
    action: str
    final_status: str
    pending_action: str | None
    status: ApplicationStatus
