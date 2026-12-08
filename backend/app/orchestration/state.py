from typing import Annotated, TypedDict


def merge_dicts(left: dict | None, right: dict | None) -> dict:
    """Reducer: parallel nodes each write one key; later updates win on the same key."""
    return {**(left or {}), **(right or {})}


class JobAnalysisState(TypedDict, total=False):
    job_id: str
    title: str
    description: str
    requirements: dict
    confirmed: dict
    confirmed_by: str


class EvaluationState(TypedDict, total=False):
    redacted_resume: str
    job_requirements: dict
    candidate_skills: list[str]
    required_skills: list[str]
    preferred_skills: list[str]
    analyses: Annotated[dict, merge_dicts]
    evaluation: dict


class ApplicationState(TypedDict, total=False):
    organization_id: str
    application_id: str
    job_id: str
    candidate_id: str
    redacted_resume: str
    job_requirements: dict
    candidate_skills: list[str]
    required_skills: list[str]
    preferred_skills: list[str]
    analyses: Annotated[dict, merge_dicts]
    evaluation: dict
    score_breakdown: dict
    outcome: str
    pending_action: str
    route_label: str
    recruiter_decision: dict
    plan: dict
    questions: Annotated[dict, merge_dicts]
    answers: dict
    round_evals: Annotated[dict, merge_dicts]
    interview_score: dict
    interview_outcome: str
    interviewer_decision: dict
    final_decision: dict
    final_status: str