import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, NotFoundError
from app.db.models import Application, ApplicationStatus, JobStatus, User, UserRole
from app.db.repositories import applications as app_repo
from app.db.repositories import candidates as candidate_repo
from app.db.repositories import resumes as resume_repo
from app.services import jobs as job_service


def _candidate_for(db: Session, user: User):
    candidate = candidate_repo.get_by_user_id(db, user.organization_id, user.id)
    if candidate is None:
        raise NotFoundError("Candidate profile not found")
    return candidate


def apply_to_job(db: Session, user: User, job_id: uuid.UUID) -> Application:
    if user.role != UserRole.candidate:
        raise NotFoundError("Job not found")
    job = job_service.get_job(db, user, job_id)
    if job.status != JobStatus.open:
        raise NotFoundError("Job not found")
    candidate = _candidate_for(db, user)
    if not resume_repo.has_parsed(db, candidate.id):
        raise AppError("Upload and parse a resume before applying")
    if app_repo.get_by_job_candidate(db, job.id, candidate.id):
        raise ConflictError("Already applied to this job")

    application = Application(
        organization_id=user.organization_id,
        job_id=job.id,
        candidate_id=candidate.id,
        status=ApplicationStatus.submitted,
        current_stage="applied",
        thread_id=f"app:{uuid.uuid4()}",
    )
    db.add(application)
    db.flush()
    application.thread_id = f"app:{application.id}"
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError("Already applied to this job") from None
    return application


def get_application(db: Session, user: User, application_id: uuid.UUID) -> Application:
    row = app_repo.get_by_id(db, user.organization_id, application_id)
    if row is None:
        raise NotFoundError("Application not found")
    if user.role == UserRole.candidate:
        candidate = _candidate_for(db, user)
        if row.candidate_id != candidate.id:
            raise NotFoundError("Application not found")
    return row


def list_applications(
    db: Session,
    user: User,
    *,
    job_id: uuid.UUID | None,
    page: int,
    size: int,
) -> tuple[list[Application], int]:
    candidate_id = None
    if user.role == UserRole.candidate:
        candidate_id = _candidate_for(db, user).id
    return app_repo.list_for_org(
        db,
        user.organization_id,
        job_id=job_id,
        candidate_id=candidate_id,
        page=page,
        size=size,
    )
