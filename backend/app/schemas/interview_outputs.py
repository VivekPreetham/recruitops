from pydantic import BaseModel, Field

from app.schemas.evaluation_outputs import EvidenceItem, Rating


class PlanRound(BaseModel):
    round_no: int = Field(ge=1, le=5)
    focus: str = Field(description="Gap, skill, or project this round covers.")
    question_count: int = Field(default=2, ge=1, le=4)


class InterviewPlan(BaseModel):
    summary: str = Field(description="Why these rounds. No numeric scores.")
    rounds: list[PlanRound] = Field(min_length=1, max_length=4)


class PlannedQuestion(BaseModel):
    text: str
    rationale: str
    targets_skill: str | None = None


class RoundQuestions(BaseModel):
    round_no: int
    questions: list[PlannedQuestion] = Field(min_length=1, max_length=4)


class RoundAnswerEval(BaseModel):
    round_no: int
    overall: Rating
    depth: Rating
    relevance: Rating
    evidence: list[EvidenceItem] = Field(default_factory=list)
