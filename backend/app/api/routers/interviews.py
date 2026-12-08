import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.db.models import User, UserRole
from app.db.session import get_db
from app.schemas.interviews import AnswersIn, InterviewerDecisionIn, InterviewOut, PlanApproveIn
from app.services import interviews as interview_service

router = APIRouter(tags=["interviews"])


@router.get("/applications/{application_id}/interview", response_model=InterviewOut)
def get_interview(
    application_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return interview_service.get_interview(db, user, application_id)


@router.post("/applications/{application_id}/interview/plan/approve", response_model=InterviewOut)
def approve_plan(
    application_id: uuid.UUID,
    body: PlanApproveIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.recruiter, UserRole.admin)),
):
    return interview_service.approve_plan(db, user, application_id, body)


@router.post("/applications/{application_id}/interview/answers", response_model=InterviewOut)
def submit_answers(
    application_id: uuid.UUID,
    body: AnswersIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.candidate)),
):
    return interview_service.submit_answers(db, user, application_id, body)


@router.post(
    "/applications/{application_id}/interview/feedback/decision",
    response_model=InterviewOut,
)
def interviewer_decision(
    application_id: uuid.UUID,
    body: InterviewerDecisionIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.recruiter, UserRole.admin)),
):
    return interview_service.submit_interviewer_decision(db, user, application_id, body)
