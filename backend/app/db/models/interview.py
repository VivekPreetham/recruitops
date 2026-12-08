import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, Numeric, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPKMixin


class InterviewStatus(str, enum.Enum):
    planning = "planning"
    awaiting_plan_approval = "awaiting_plan_approval"
    awaiting_answers = "awaiting_answers"
    evaluating = "evaluating"
    awaiting_interviewer_review = "awaiting_interviewer_review"
    completed = "completed"


class Interview(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "interviews"
    __table_args__ = (UniqueConstraint("application_id", name="uq_interviews_application"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), index=True, nullable=False
    )
    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[InterviewStatus] = mapped_column(
        Enum(InterviewStatus, name="interview_status"),
        default=InterviewStatus.planning,
        nullable=False,
    )
    plan: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)


class InterviewQuestion(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "interview_questions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), index=True, nullable=False
    )
    interview_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("interviews.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    round_no: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    targets_skill_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id"), nullable=True
    )


class InterviewAnswer(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "interview_answers"
    __table_args__ = (UniqueConstraint("question_id", name="uq_interview_answers_question"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), index=True, nullable=False
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("interview_questions.id", ondelete="CASCADE"),
        nullable=False,
    )
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class InterviewFeedback(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "interview_feedback"
    __table_args__ = (UniqueConstraint("interview_id", name="uq_interview_feedback_interview"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), index=True, nullable=False
    )
    interview_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("interviews.id", ondelete="CASCADE"),
        nullable=False,
    )
    ai_evaluation: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    final_score: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    interviewer_override: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
