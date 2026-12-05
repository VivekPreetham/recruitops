import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.db.models import ResumeStatus


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    parsed: dict
    skills: list[str] = []
    redacted_text: str | None = None
    total_years: Decimal | None
    parser_version: str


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
    profile: ProfileOut | None = None
