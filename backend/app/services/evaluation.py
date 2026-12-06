import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ConflictError, ForbiddenError, NotFoundError
from app.db.models import (
    ApplicationStatus,
    Evaluation,
    EvaluationEvidence,
    RequirementSkillLevel,
    User,
    UserRole,
)
from app.db.repositories import applications as app_repo
from app.db.repositories import evaluations as eval_repo
from app.db.repositories import profiles as profile_repo
from app.orchestration.subgraphs.evaluation import build_evaluation_subgraph
from app.schemas.evaluations import EvaluationOut
from app.services import scoring as scoring_service
from app.services import skills as skill_service
from app.services.applications import get_application

STAFF = (UserRole.recruiter, UserRole.admin)

_STATUS = {
    "recruiter_review": ApplicationStatus.awaiting_recruiter_review,
    "needs_review": ApplicationStatus.needs_review,
    "reject_recommended": ApplicationStatus.awaiting_recruiter_review,
}


def _graph():
    return build_evaluation_subgraph()


def _require_staff(user: User) -> None:
    if user.role not in STAFF:
        raise ForbiddenError("Insufficient Permissions")


def _to_out(row: Evaluation, evidence: list[EvaluationEvidence]) -> EvaluationOut:
    return EvaluationOut(
        id=row.id,
        application_id=row.application_id,
        requirements_version=row.requirements_version,
        scoring_config_version=row.scoring_config_version,
        llm_output=row.llm_output,
        score_breakdown=row.score_breakdown,
        final_score=float(row.final_score) if row.final_score is not None else 0.0,
        recommendation=row.recommendation,
        outcome=row.outcome,
        model=row.model,
        is_replay=row.is_replay,
        evidence=evidence,
        created_at=row.created_at,
    )


def _evidence_rows(evaluation_id: uuid.UUID, analyses: dict, evaluation: dict) -> list[EvaluationEvidence]:
    rows: list[EvaluationEvidence] = []
    for dimension in ("resume", "experience", "education"):
        for item in (analyses.get(dimension) or {}).get("evidence") or []:
            rows.append(
                EvaluationEvidence(
                    evaluation_id=evaluation_id,
                    dimension=dimension,
                    claim=item.get("claim") or "",
                    evidence_text=item.get("evidence") or "",
                    source_ref=dimension,
                )
            )
    for item in (analyses.get("skills") or {}).get("items") or []:
        rows.append(
            EvaluationEvidence(
                evaluation_id=evaluation_id,
                dimension="skills",
                claim=f"{item.get('skill')}:{item.get('status')}",
                evidence_text=item.get("evidence") or "",
                source_ref="skills",
                impact=item.get("status"),
            )
        )
    for kind in ("strengths", "weaknesses", "risks", "missing_requirements"):
        for text in evaluation.get(kind) or []:
            rows.append(
                EvaluationEvidence(
                    evaluation_id=evaluation_id,
                    dimension="evaluation",
                    claim=text,
                    evidence_text=text,
                    source_ref="evaluation",
                    impact=kind,
                )
            )
    return rows


def evaluate_application(db: Session, user: User, application_id: uuid.UUID) -> EvaluationOut:
    _require_staff(user)
    application = get_application(db, user, application_id)
    reqs = eval_repo.latest_requirements(db, user.organization_id, application.job_id)
    if reqs is None:
        raise ConflictError("Job requirements are not confirmed")
    profile = profile_repo.get_latest_parsed(db, user.organization_id, application.candidate_id)
    if profile is None:
        raise AppError("Candidate has no parsed resume")

    required = skill_service.skill_names_for_requirements(
        db, reqs.id, RequirementSkillLevel.required
    )
    preferred = skill_service.skill_names_for_requirements(
        db, reqs.id, RequirementSkillLevel.preferred
    )
    candidate_skills = skill_service.canonical_names_for_profile(db, profile.id)

    graph_out = _graph().invoke(
        {
            "redacted_resume": profile.redacted_text or "",
            "job_requirements": reqs.data,
            "candidate_skills": candidate_skills,
            "required_skills": required,
            "preferred_skills": preferred,
        }
    )
    analyses = graph_out["analyses"]
    evaluation = graph_out["evaluation"]
    if "final_score" in evaluation:
        raise AppError("LLM evaluation included a numeric score")

    experience = analyses["experience"]
    education = analyses["education"]
    required_match = scoring_service.skill_match(required, candidate_skills)
    breakdown = scoring_service.score(
        candidate_skills=candidate_skills,
        required_skills=required,
        preferred_skills=preferred,
        ratings={
            "experience": experience["overall"],
            "responsibilities": experience["responsibilities"],
            "education": education["overall"],
        },
        missing_required=required_match < 1.0,
    )

    row = Evaluation(
        application_id=application.id,
        organization_id=user.organization_id,
        requirements_version=reqs.version,
        scoring_config_version=breakdown["version"],
        llm_output={"analyses": analyses, "evaluation": evaluation},
        score_breakdown=breakdown,
        final_score=Decimal(str(breakdown["final_score"])),
        recommendation=evaluation["recommendation"],
        outcome=breakdown["outcome"],
        model=get_settings().llm_model,
        is_replay=False,
    )
    db.add(row)
    db.flush()
    for evidence in _evidence_rows(row.id, analyses, evaluation):
        db.add(evidence)

    application.status = _STATUS[breakdown["outcome"]]
    application.current_stage = "evaluation"
    application.pending_action = "recruiter_decision"
    db.commit()
    db.refresh(row)
    return _to_out(row, eval_repo.evidence_for(db, row.id))


def get_evaluation(db: Session, user: User, application_id: uuid.UUID) -> EvaluationOut:
    _require_staff(user)
    application = get_application(db, user, application_id)
    row = eval_repo.latest_for_application(db, user.organization_id, application.id)
    if row is None:
        raise NotFoundError("Evaluation not found")
    return _to_out(row, eval_repo.evidence_for(db, row.id))
