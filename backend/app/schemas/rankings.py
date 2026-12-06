import uuid
from datetime import datetime

from pydantic import BaseModel

from app.db.models import ApplicationStatus


class RankingRow(BaseModel):
    application_id: uuid.UUID
    candidate_id: uuid.UUID
    candidate_name: str
    status: ApplicationStatus
    pending_action: str | None
    evaluation_id: uuid.UUID
    final_score: float
    outcome: str
    recommendation: str
    evaluated_at: datetime
