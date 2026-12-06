import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import CandidateProfile


def get_by_resume_id(
    db: Session, org_id: uuid.UUID, resume_id: uuid.UUID
) -> CandidateProfile | None:
    return db.scalar(
        select(CandidateProfile).where(
            CandidateProfile.resume_id == resume_id,
            CandidateProfile.organization_id == org_id,
        )
    )
