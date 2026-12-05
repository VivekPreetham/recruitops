import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Candidate


def get_by_user_id(db: Session, org_id: uuid.UUID, user_id: uuid.UUID) -> Candidate | None:
    return db.scalar(
        select(Candidate).where(
            Candidate.user_id == user_id,
            Candidate.organization_id == org_id,
        )
    )
