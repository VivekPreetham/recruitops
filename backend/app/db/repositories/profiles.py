import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import CandidateProfile, Resume, ResumeStatus


def get_by_resume_id(
    db: Session, org_id: uuid.UUID, resume_id: uuid.UUID
) -> CandidateProfile | None:
    return db.scalar(
        select(CandidateProfile).where(
            CandidateProfile.resume_id == resume_id,
            CandidateProfile.organization_id == org_id,
        )
    )


def get_latest_parsed(
    db: Session, org_id: uuid.UUID, candidate_id: uuid.UUID
) -> CandidateProfile | None:
    return db.scalar(
        select(CandidateProfile)
        .join(Resume, Resume.id == CandidateProfile.resume_id)
        .where(
            CandidateProfile.organization_id == org_id,
            CandidateProfile.candidate_id == candidate_id,
            Resume.status == ResumeStatus.parsed,
        )
        .order_by(CandidateProfile.created_at.desc())
    )
