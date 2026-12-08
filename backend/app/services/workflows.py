import json
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import RecruitmentEvent, User
from app.services.applications import get_application
from app.services.evaluation import _require_staff


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


def collect_progress(db: Session, user: User, application_id: uuid.UUID) -> list[str]:
    _require_staff(user)
    application = get_application(db, user, application_id)
    chunks: list[str] = []
    events = db.scalars(
        select(RecruitmentEvent)
        .where(
            RecruitmentEvent.organization_id == user.organization_id,
            RecruitmentEvent.application_id == application.id,
        )
        .order_by(RecruitmentEvent.created_at, RecruitmentEvent.id)
    )
    for event in events:
        if event.event_type == "graph_update":
            chunks.append(_sse("progress", event.payload))
        elif event.event_type == "evaluation_completed":
            chunks.append(_sse("evaluation", event.payload))
        elif event.event_type == "recruiter_decision":
            chunks.append(_sse("decision", event.payload))
        elif event.event_type in (
            "interview_plan_approved",
            "interview_answers_submitted",
            "interviewer_review",
            "final_decision",
        ):
            chunks.append(_sse(event.event_type, event.payload))
    if application.pending_action:
        chunks.append(
            _sse(
                "interrupt",
                {"pending_action": application.pending_action, "stage": application.current_stage},
            )
        )
    else:
        chunks.append(
            _sse("done", {"stage": application.current_stage, "status": application.status.value})
        )
    return chunks
