import uuid
from datetime import UTC, datetime
from decimal import Decimal

from langgraph.types import Command
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, ForbiddenError, NotFoundError
from app.db.models import (
    ActorType,
    Application,
    ApplicationStatus,
    Interview,
    InterviewAnswer,
    InterviewFeedback,
    InterviewQuestion,
    InterviewStatus,
    User,
    UserRole,
    WorkflowRunStatus,
)
from app.schemas.interviews import (
    AnswersIn,
    InterviewerDecisionIn,
    InterviewOut,
    PlanApproveIn,
    QuestionOut,
)
from app.services import evaluation as evaluation_service
from app.services.applications import get_application

STAFF = (UserRole.recruiter, UserRole.admin)


def _graph():
    return evaluation_service._graph()


def _require_staff(user: User) -> None:
    if user.role not in STAFF:
        raise ForbiddenError("Insufficient Permissions")


def _interview_for(db: Session, org_id: uuid.UUID, application_id: uuid.UUID) -> Interview | None:
    return db.scalar(
        select(Interview).where(
            Interview.organization_id == org_id,
            Interview.application_id == application_id,
        )
    )


def _questions(db: Session, interview_id: uuid.UUID) -> list[InterviewQuestion]:
    return list(
        db.scalars(
            select(InterviewQuestion)
            .where(InterviewQuestion.interview_id == interview_id)
            .order_by(InterviewQuestion.round_no, InterviewQuestion.created_at)
        )
    )


def _answer_map(db: Session, question_ids: list[uuid.UUID]) -> dict[uuid.UUID, InterviewAnswer]:
    if not question_ids:
        return {}
    rows = db.scalars(
        select(InterviewAnswer).where(InterviewAnswer.question_id.in_(question_ids))
    )
    return {row.question_id: row for row in rows}


def _to_out(
    db: Session,
    application: Application,
    interview: Interview,
    *,
    include_eval: bool,
) -> InterviewOut:
    qs = _questions(db, interview.id)
    answers = _answer_map(db, [q.id for q in qs])
    feedback = db.scalar(
        select(InterviewFeedback).where(InterviewFeedback.interview_id == interview.id)
    )
    return InterviewOut(
        id=interview.id,
        application_id=interview.application_id,
        status=interview.status.value,
        plan=interview.plan or {},
        questions=[
            QuestionOut(
                id=q.id,
                round_no=q.round_no,
                text=q.text,
                rationale=q.rationale,
                answer_text=(answers[q.id].answer_text if q.id in answers else None),
            )
            for q in qs
        ],
        ai_evaluation=(feedback.ai_evaluation if feedback and include_eval else None),
        final_score=(
            float(feedback.final_score)
            if include_eval and feedback and feedback.final_score is not None
            else None
        ),
        interviewer_override=(feedback.interviewer_override if feedback and include_eval else None),
        interview_outcome=None,
        pending_action=application.pending_action,
        created_at=interview.created_at,
    )


def get_interview(db: Session, user: User, application_id: uuid.UUID) -> InterviewOut:
    application = get_application(db, user, application_id)
    interview = _interview_for(db, user.organization_id, application.id)
    if interview is None:
        raise NotFoundError("Interview not found")
    include_eval = user.role in STAFF
    return _to_out(db, application, interview, include_eval=include_eval)


def persist_after_advance(db: Session, user: User, application: Application, values: dict) -> None:
    interview = _interview_for(db, user.organization_id, application.id)
    if interview is None:
        interview = Interview(
            organization_id=user.organization_id,
            application_id=application.id,
            status=InterviewStatus.awaiting_plan_approval,
            plan=values.get("plan") or {},
        )
        db.add(interview)
    else:
        interview.plan = values.get("plan") or interview.plan
        interview.status = InterviewStatus.awaiting_plan_approval
    application.status = ApplicationStatus.interview_planning
    application.current_stage = "interview_planning"
    application.pending_action = values.get("pending_action") or "approve_plan"


def approve_plan(
    db: Session, user: User, application_id: uuid.UUID, body: PlanApproveIn
) -> InterviewOut:
    _require_staff(user)
    application = get_application(db, user, application_id)
    if application.pending_action != "approve_plan":
        raise ConflictError("Interview plan is not awaiting approval")
    graph, config = _graph(), evaluation_service._config(application.thread_id)
    payload = {"approved": True}
    if body.plan:
        payload["plan"] = body.plan.model_dump()
    try:
        evaluation_service._record_stream(
            db,
            graph,
            Command(resume=payload),
            config,
            user.organization_id,
            application.id,
            ActorType.user,
            user.id,
        )
    except ValueError as exc:
        raise AppError(str(exc)) from exc
    values = graph.get_state(config).values
    interview = _interview_for(db, user.organization_id, application.id)
    if interview is None:
        raise NotFoundError("Interview not found")
    interview.plan = values.get("plan") or interview.plan
    interview.status = InterviewStatus.awaiting_answers
    existing = _questions(db, interview.id)
    if not existing:
        for round_key, bundle in sorted((values.get("questions") or {}).items(), key=lambda x: x[0]):
            round_no = int((bundle or {}).get("round_no") or round_key)
            for item in (bundle or {}).get("questions") or []:
                db.add(
                    InterviewQuestion(
                        organization_id=user.organization_id,
                        interview_id=interview.id,
                        round_no=round_no,
                        text=item.get("text") or "",
                        rationale=item.get("rationale"),
                    )
                )
    application.status = ApplicationStatus.awaiting_candidate
    application.current_stage = "awaiting_candidate"
    application.pending_action = "await_answers"
    run = evaluation_service._latest_run(db, user.organization_id, application.id)
    if run is not None:
        run.status = WorkflowRunStatus.paused
    evaluation_service._add_event(
        db,
        org_id=user.organization_id,
        application_id=application.id,
        event_type="interview_plan_approved",
        actor_type=ActorType.user,
        actor_id=user.id,
        payload={"pending_action": "await_answers"},
    )
    db.commit()
    db.refresh(interview)
    return _to_out(db, application, interview, include_eval=True)


def submit_answers(db: Session, user: User, application_id: uuid.UUID, body: AnswersIn) -> InterviewOut:
    if user.role != UserRole.candidate:
        raise ForbiddenError("Insufficient Permissions")
    application = get_application(db, user, application_id)
    if application.pending_action != "await_answers":
        raise ConflictError("Interview is not awaiting answers")
    interview = _interview_for(db, user.organization_id, application.id)
    if interview is None:
        raise NotFoundError("Interview not found")
    questions = _questions(db, interview.id)
    wanted = {row.id: row for row in questions}
    incoming = {item.question_id: item.answer_text.strip() for item in body.answers}
    if set(wanted) != set(incoming):
        raise AppError("Submit an answer for every interview question")
    now = datetime.now(UTC)
    for qid, text in incoming.items():
        db.add(
            InterviewAnswer(
                organization_id=user.organization_id,
                question_id=qid,
                answer_text=text,
                submitted_at=now,
            )
        )
    graph_answers = {}
    for q in questions:
        same_round = [x for x in questions if x.round_no == q.round_no]
        idx = same_round.index(q)
        graph_answers[f"{q.round_no}:{idx}"] = incoming[q.id]
    graph, config = _graph(), evaluation_service._config(application.thread_id)
    try:
        evaluation_service._record_stream(
            db,
            graph,
            Command(resume={"answers": graph_answers}),
            config,
            user.organization_id,
            application.id,
            ActorType.user,
            user.id,
        )
    except ValueError as exc:
        raise AppError(str(exc)) from exc
    values = graph.get_state(config).values
    if "final_score" in (values.get("evaluation") or {}):
        raise AppError("LLM evaluation included a numeric score")
    interview.status = InterviewStatus.awaiting_interviewer_review
    score = values.get("interview_score") or {}
    db.add(
        InterviewFeedback(
            organization_id=user.organization_id,
            interview_id=interview.id,
            ai_evaluation={
                "round_evals": values.get("round_evals") or {},
                "score": score,
            },
            final_score=Decimal(str(score.get("final_score") or 0)),
        )
    )
    application.status = ApplicationStatus.interview_evaluation
    application.current_stage = "interview_evaluation"
    application.pending_action = values.get("pending_action") or "interviewer_review"
    run = evaluation_service._latest_run(db, user.organization_id, application.id)
    if run is not None:
        run.status = WorkflowRunStatus.paused
    evaluation_service._add_event(
        db,
        org_id=user.organization_id,
        application_id=application.id,
        event_type="interview_answers_submitted",
        actor_type=ActorType.user,
        actor_id=user.id,
        payload={"interview_score": score.get("final_score")},
    )
    db.commit()
    db.refresh(interview)
    return _to_out(db, application, interview, include_eval=False)


def submit_interviewer_decision(
    db: Session, user: User, application_id: uuid.UUID, body: InterviewerDecisionIn
) -> InterviewOut:
    _require_staff(user)
    application = get_application(db, user, application_id)
    if application.pending_action != "interviewer_review":
        raise ConflictError("Interview is not awaiting interviewer review")
    graph, config = _graph(), evaluation_service._config(application.thread_id)
    try:
        evaluation_service._record_stream(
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
    values = graph.get_state(config).values
    interview = _interview_for(db, user.organization_id, application.id)
    if interview is None:
        raise NotFoundError("Interview not found")
    feedback = db.scalar(
        select(InterviewFeedback).where(InterviewFeedback.interview_id == interview.id)
    )
    if feedback is not None:
        feedback.interviewer_override = body.model_dump()
        feedback.decided_by = user.id
    interview.status = InterviewStatus.awaiting_interviewer_review
    application.status = ApplicationStatus.awaiting_final_decision
    application.current_stage = "awaiting_final_decision"
    application.pending_action = values.get("pending_action") or "final_decision"
    run = evaluation_service._latest_run(db, user.organization_id, application.id)
    if run is not None:
        run.status = WorkflowRunStatus.paused
    evaluation_service._add_event(
        db,
        org_id=user.organization_id,
        application_id=application.id,
        event_type="interviewer_review",
        actor_type=ActorType.user,
        actor_id=user.id,
        payload={"action": body.action, "outcome": values.get("interview_outcome")},
    )
    db.commit()
    db.refresh(interview)
    return _to_out(db, application, interview, include_eval=True)
