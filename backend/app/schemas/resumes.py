import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.db.models import ResumeStatus


class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    candidate_id: uuid.UUID
    sha256: str
    mime: str
    size: int
    status: ResumeStatus
    error: str | None
    created_at: datetime
