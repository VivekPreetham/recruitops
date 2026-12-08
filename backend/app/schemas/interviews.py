import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PlanRoundIn(BaseModel):
    round_no: int
    focus: str
    question_count: int = 2


class InterviewPlanIn(BaseModel):
    summary: str = ""
    rounds: list[PlanRoundIn] = Field(min_length=1)


class PlanApproveIn(BaseModel):
    plan: InterviewPlanIn | None = None


class AnswerIn(BaseModel):
    question_id: uuid.UUID
    answer_text: str = Field(min_length=1)


class AnswersIn(BaseModel):
    answers: list[AnswerIn] = Field(min_length=1)


class InterviewerDecisionIn(BaseModel):
    action: Literal["confirm", "reject", "override_advance"]
    notes: str | None = None
    override_reason: str | None = None

    @model_validator(mode="after")
    def override_needs_reason(self):
        if self.action == "override_advance" and not (self.override_reason or "").strip():
            raise ValueError("override_advance requires override_reason")
        return self


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    round_no: int
    text: str
    rationale: str | None = None
    answer_text: str | None = None


class InterviewOut(BaseModel):
    id: uuid.UUID
    application_id: uuid.UUID
    status: str
    plan: dict
    questions: list[QuestionOut] = Field(default_factory=list)
    ai_evaluation: dict | None = None
    final_score: float | None = None
    interviewer_override: dict | None = None
    interview_outcome: str | None = None
    pending_action: str | None = None
    created_at: datetime
