import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.db.models import ApplicationStatus


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    job_id: uuid.UUID
    candidate_id: uuid.UUID
    status: ApplicationStatus
    current_stage: str
    pending_action: str | None
    thread_id: str
    created_at: datetime
