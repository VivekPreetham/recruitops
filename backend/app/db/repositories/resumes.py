import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Resume, ResumeStatus


def get_by_id(db: Session, org_id: uuid.UUID, resume_id: uuid.UUID) -> Resume | None:
    return db.scalar(
        select(Resume).where(Resume.id == resume_id, Resume.organization_id == org_id)
    )


def get_by_hash(db: Session, candidate_id: uuid.UUID, sha256: str) -> Resume | None:
    return db.scalar(
        select(Resume).where(Resume.candidate_id == candidate_id, Resume.sha256 == sha256)
    )


def latest_for_candidate(db: Session, org_id: uuid.UUID, candidate_id: uuid.UUID) -> Resume | None:
    return db.scalar(
        select(Resume)
        .where(Resume.organization_id == org_id, Resume.candidate_id == candidate_id)
        .order_by(Resume.created_at.desc())
    )


def has_parsed(db: Session, candidate_id: uuid.UUID) -> bool:
    return (
        db.scalar(
            select(Resume.id).where(
                Resume.candidate_id == candidate_id,
                Resume.status == ResumeStatus.parsed,
            )
        )
        is not None
    )
