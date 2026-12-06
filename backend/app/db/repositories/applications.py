import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Application


def get_by_id(db: Session, org_id: uuid.UUID, application_id: uuid.UUID) -> Application | None:
    return db.scalar(
        select(Application).where(
            Application.id == application_id,
            Application.organization_id == org_id,
        )
    )


def get_by_job_candidate(
    db: Session, job_id: uuid.UUID, candidate_id: uuid.UUID
) -> Application | None:
    return db.scalar(
        select(Application).where(
            Application.job_id == job_id,
            Application.candidate_id == candidate_id,
        )
    )


def list_for_org(
    db: Session,
    org_id: uuid.UUID,
    *,
    job_id: uuid.UUID | None,
    candidate_id: uuid.UUID | None,
    page: int,
    size: int,
) -> tuple[list[Application], int]:
    q = select(Application).where(Application.organization_id == org_id)
    if job_id is not None:
        q = q.where(Application.job_id == job_id)
    if candidate_id is not None:
        q = q.where(Application.candidate_id == candidate_id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items = db.scalars(
        q.order_by(Application.created_at.desc()).offset((page - 1) * size).limit(size)
    ).all()
    return list(items), total
