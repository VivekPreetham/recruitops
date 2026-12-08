import uuid
from datetime import UTC, datetime
from decimal import Decimal

from langgraph.types import Command
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ConflictError, ForbiddenError, NotFoundError
from app.db.models import (
    ActorType,
    ApplicationStatus,
    Evaluation,
    EvaluationEvidence,
    Interview,
    RecruiterDecision,
    RecruiterDecisionAction,
    RecruitmentEvent,
    RequirementSkillLevel,
    User,
    UserRole,
    WorkflowRun,
    WorkflowRunStatus,
)
from app.db.models.interview import InterviewStatus
from app.db.repositories import evaluations as eval_repo
from app.db.repositories import profiles as profile_repo
from app.orchestration.checkpointer import get_checkpointer
from app.orchestration.graphs.application import build_application_graph
from app.schemas.evaluations import DecisionIn, DecisionOut, EvaluationOut
from app.services import idempotency as idempotency_service
from app.services import skills as skill_service
from app.services.applications import get_application

STAFF = (UserRole.recruiter, UserRole.admin)
GRAPH_NAME = "application"

_STATUS = {
    "recruiter_review": ApplicationStatus.awaiting_recruiter_review,
    "needs_review": ApplicationStatus.needs_review,
    "reject_recommended": ApplicationStatus.awaiting_recruiter_review,
}


def _graph():
    return build_application_graph(get_checkpointer())


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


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


def _latest_run(db: Session, org_id: uuid.UUID, application_id: uuid.UUID) -> WorkflowRun | None:
    return db.scalar(
        select(WorkflowRun)
        .where(
            WorkflowRun.organization_id == org_id,
            WorkflowRun.application_id == application_id,
        )
        .order_by(WorkflowRun.started_at.desc())
    )


def _add_event(
    db: Session,
    *,
    org_id: uuid.UUID,
    application_id: uuid.UUID,
    event_type: str,
    actor_type: ActorType,
    actor_id: uuid.UUID | None,
    payload: dict,
) -> None:
    db.add(
        RecruitmentEvent(
            organization_id=org_id,
            application_id=application_id,
            event_type=event_type,
            actor_type=actor_type,
            actor_id=actor_id,
            payload=payload,
        )
    )


def _record_stream(db, graph, payload, config, org_id, application_id, actor_type, actor_id=None):
    for chunk in graph.stream(payload, config, stream_mode="updates"):
        if not isinstance(chunk, dict):
            continue
        for node_name in chunk:
            if str(node_name).startswith("__"):
                continue
            _add_event(
                db,
                org_id=org_id,
                application_id=application_id,
                event_type="graph_update",
                actor_type=actor_type,
                actor_id=actor_id,
                payload={"node": node_name},
            )


def evaluate_application(
    db: Session,
    user: User,
    application_id: uuid.UUID,
    idempotency_key: str | None = None,
) -> EvaluationOut:
    _require_staff(user)
    application = get_application(db, user, application_id)
    return idempotency_service.replay_or_run(
        db,
        organization_id=user.organization_id,
        key=idempotency_key,
        payload={"op": "evaluate", "application_id": str(application_id)},
        schema=EvaluationOut,
        run=lambda: _evaluate_application(db, user, application),
    )


def _evaluate_application(db: Session, user: User, application) -> EvaluationOut:
    reqs = eval_repo.latest_requirements(db, user.organization_id, application.job_id)
    if reqs is None:
        raise ConflictError("Job requirements are not confirmed")
    profile = profile_repo.get_latest_parsed(db, user.organization_id, application.candidate_id)
    if profile is None:
        raise AppError("Candidate has no parsed resume")

    graph, config = _graph(), _config(application.thread_id)
    if graph.get_state(config).next:
        raise ConflictError("Application workflow is already in progress")

    required = skill_service.skill_names_for_requirements(
        db, reqs.id, RequirementSkillLevel.required
    )
    preferred = skill_service.skill_names_for_requirements(
        db, reqs.id, RequirementSkillLevel.preferred
    )
    candidate_skills = skill_service.canonical_names_for_profile(db, profile.id)
    started = datetime.now(UTC)
    run = WorkflowRun(
        organization_id=user.organization_id,
        application_id=application.id,
        thread_id=application.thread_id,
        graph_name=GRAPH_NAME,
        status=WorkflowRunStatus.running,
        started_at=started,
    )
    db.add(run)
    db.flush()

    try:
        _record_stream(
            db,
            graph,
            {
                "organization_id": str(user.organization_id),
                "application_id": str(application.id),
                "job_id": str(application.job_id),
                "candidate_id": str(application.candidate_id),
                "redacted_resume": profile.redacted_text or "",
                "job_requirements": reqs.data,
                "candidate_skills": candidate_skills,
                "required_skills": required,
                "preferred_skills": preferred,
            },
            config,
            user.organization_id,
            application.id,
            ActorType.ai,
        )
    except Exception as exc:
        run.status = WorkflowRunStatus.failed
        run.finished_at = datetime.now(UTC)
        run.error = str(exc)[:500]
        db.commit()
        raise

    snap = graph.get_state(config)
    values = snap.values
    analyses = values["analyses"]
    evaluation = values["evaluation"]
    breakdown = values["score_breakdown"]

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
    run.status = WorkflowRunStatus.paused
    _add_event(
        db,
        org_id=user.organization_id,
        application_id=application.id,
        event_type="evaluation_completed",
        actor_type=ActorType.ai,
        actor_id=None,
        payload={"outcome": breakdown["outcome"], "final_score": breakdown["final_score"]},
    )
    db.commit()
    db.refresh(row)
    return _to_out(row, eval_repo.evidence_for(db, row.id))


def submit_decision(
    db: Session,
    user: User,
    application_id: uuid.UUID,
    body: DecisionIn,
    idempotency_key: str | None = None,
) -> DecisionOut:
    _require_staff(user)
    application = get_application(db, user, application_id)
    return idempotency_service.replay_or_run(
        db,
        organization_id=user.organization_id,
        key=idempotency_key,
        payload={"op": "decision", "application_id": str(application_id), **body.model_dump()},
        schema=DecisionOut,
        run=lambda: _submit_decision(db, user, application, body),
    )


def _submit_decision(db: Session, user: User, application, body: DecisionIn) -> DecisionOut:
    graph, config = _graph(), _config(application.thread_id)
    snap = graph.get_state(config)
    next_nodes = snap.next or ()
    if "recruiter_decision" in next_nodes:
        return _resume_recruiter(db, user, application, body, graph, config)
    if "final_decision" in next_nodes:
        return _resume_final(db, user, application, body, graph, config)
    raise ConflictError("No recruiter decision is pending")


def _resume_recruiter(db, user, application, body, graph, config) -> DecisionOut:
    if body.action == "hire":
        raise AppError("hire is only valid at final decision")
    try:
        _record_stream(
            db,
            graph,
            Command(resume=body.model_dump()),
            config,
            user.organization_id,
            application.id,
            ActorType.user,
            user.id,
        )
    except ValueError as exc:
        raise AppError(str(exc)) from exc

    done = graph.get_state(config)
    decision = done.values["recruiter_decision"]
    now = datetime.now(UTC)
    db.add(
        RecruiterDecision(
            organization_id=user.organization_id,
            application_id=application.id,
            stage="recruiter_review",
            ai_recommendation=(done.values.get("evaluation") or {}).get("recommendation"),
            action=RecruiterDecisionAction(decision["action"]),
            notes=decision.get("notes"),
            override_reason=decision.get("override_reason"),
            decided_by=user.id,
            decided_at=now,
        )
    )
    _add_event(
        db,
        org_id=user.organization_id,
        application_id=application.id,
        event_type="recruiter_decision",
        actor_type=ActorType.user,
        actor_id=user.id,
        payload={"action": decision["action"]},
    )
    if decision["action"] == "reject":
        application.status = ApplicationStatus.rejected
        application.current_stage = "rejected"
        application.pending_action = None
        run = _latest_run(db, user.organization_id, application.id)
        if run is not None:
            run.status = WorkflowRunStatus.succeeded
            run.finished_at = now
            run.error = None
        db.commit()
        return DecisionOut(
            application_id=application.id,
            action=decision["action"],
            final_status="rejected",
            pending_action=None,
            status=application.status,
        )

    from app.services.interviews import persist_after_advance

    persist_after_advance(db, user, application, done.values)
    run = _latest_run(db, user.organization_id, application.id)
    if run is not None:
        run.status = WorkflowRunStatus.paused
        run.error = None
    db.commit()
    return DecisionOut(
        application_id=application.id,
        action=decision["action"],
        final_status="interview_planning",
        pending_action=application.pending_action,
        status=application.status,
    )


def _resume_final(db, user, application, body, graph, config) -> DecisionOut:
    if body.action not in ("hire", "reject"):
        raise AppError("Final decision must be hire or reject")
    try:
        _record_stream(
            db,
            graph,
            Command(resume={"action": body.action, "notes": body.notes}),
            config,
            user.organization_id,
            application.id,
            ActorType.user,
            user.id,
        )
    except ValueError as exc:
        raise AppError(str(exc)) from exc
    done = graph.get_state(config)
    final_status = done.values.get("final_status") or (
        "hired" if body.action == "hire" else "rejected"
    )
    now = datetime.now(UTC)
    _add_event(
        db,
        org_id=user.organization_id,
        application_id=application.id,
        event_type="final_decision",
        actor_type=ActorType.user,
        actor_id=user.id,
        payload={"action": body.action, "final_status": final_status},
    )
    run = _latest_run(db, user.organization_id, application.id)
    if run is not None:
        run.status = WorkflowRunStatus.succeeded
        run.finished_at = now
        run.error = None
    if final_status == "hired":
        application.status = ApplicationStatus.hired
    else:
        application.status = ApplicationStatus.rejected
    application.current_stage = final_status
    application.pending_action = None
    interview = db.scalar(
        select(Interview).where(Interview.application_id == application.id)
    )
    if interview is not None:
        interview.status = InterviewStatus.completed
    db.commit()
    return DecisionOut(
        application_id=application.id,
        action=body.action,
        final_status=final_status,
        pending_action=None,
        status=application.status,
    )


def get_evaluation(db: Session, user: User, application_id: uuid.UUID) -> EvaluationOut:
    _require_staff(user)
    application = get_application(db, user, application_id)
    row = eval_repo.latest_for_application(db, user.organization_id, application.id)
    if row is None:
        raise NotFoundError("Evaluation not found")
    return _to_out(row, eval_repo.evidence_for(db, row.id))
