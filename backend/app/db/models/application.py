import enum
import uuid

from sqlalchemy import Enum, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPKMixin


class ApplicationStatus(str, enum.Enum):
    submitted = "submitted"
    processing = "processing"
    awaiting_recruiter_review = "awaiting_recruiter_review"
    needs_review = "needs_review"
    interview_planning = "interview_planning"
    awaiting_candidate = "awaiting_candidate"
    interview_evaluation = "interview_evaluation"
    awaiting_final_decision = "awaiting_final_decision"
    rejected = "rejected"
    hired = "hired"
    failed = "failed"


class Application(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("job_id", "candidate_id", name="uq_applications_job_candidate"),
        Index("ix_applications_job_status", "job_id", "status"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), index=True, nullable=False
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("candidates.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[ApplicationStatus] = mapped_column(
        Enum(ApplicationStatus, name="application_status"),
        default=ApplicationStatus.submitted,
        nullable=False,
    )
    current_stage: Mapped[str] = mapped_column(String(80), default="applied", nullable=False)
    pending_action: Mapped[str | None] = mapped_column(String(80), nullable=True)
    thread_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
