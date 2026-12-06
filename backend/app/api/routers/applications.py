import uuid

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.db.models import User, UserRole
from app.db.session import get_db
from app.schemas.applications import ApplicationOut
from app.schemas.common import Page
from app.schemas.evaluations import DecisionIn, DecisionOut, EvaluationOut
from app.services import applications as application_service
from app.services import evaluation as evaluation_service

router = APIRouter(tags=["applications"])


@router.post(
    "/jobs/{job_id}/apply",
    response_model=ApplicationOut,
    status_code=201,
)
def apply_to_job(
    job_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.candidate)),
):
    return application_service.apply_to_job(db, user, job_id)


@router.get("/applications", response_model=Page[ApplicationOut])
def list_applications(
    job_id: uuid.UUID | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    items, total = application_service.list_applications(
        db, user, job_id=job_id, page=page, size=size
    )
    return Page(items=items, total=total, page=page, size=size)


@router.get("/me/applications", response_model=Page[ApplicationOut])
def list_my_applications(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.candidate)),
):
    items, total = application_service.list_applications(
        db, user, job_id=None, page=page, size=size
    )
    return Page(items=items, total=total, page=page, size=size)


@router.get("/applications/{application_id}", response_model=ApplicationOut)
def get_application(
    application_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return application_service.get_application(db, user, application_id)


@router.post(
    "/applications/{application_id}/evaluate",
    response_model=EvaluationOut,
)
def evaluate_application(
    application_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.recruiter, UserRole.admin)),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    return evaluation_service.evaluate_application(
        db, user, application_id, idempotency_key=idempotency_key
    )


@router.get("/applications/{application_id}/evaluation", response_model=EvaluationOut)
def get_evaluation(
    application_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.recruiter, UserRole.admin)),
):
    return evaluation_service.get_evaluation(db, user, application_id)


@router.post(
    "/applications/{application_id}/decision",
    response_model=DecisionOut,
)
def submit_decision(
    application_id: uuid.UUID,
    body: DecisionIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.recruiter, UserRole.admin)),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    return evaluation_service.submit_decision(
        db, user, application_id, body, idempotency_key=idempotency_key
    )
