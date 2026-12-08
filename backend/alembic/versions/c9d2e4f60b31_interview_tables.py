"""interview tables and application interview statuses

Revision ID: c9d2e4f60b31
Revises: b1c4e6d80a12
Create Date: 2026-12-06 21:34:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "c9d2e4f60b31"
down_revision: Union[str, Sequence[str], None] = "b1c4e6d80a12"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE application_status ADD VALUE IF NOT EXISTS 'interview_planning'")
    op.execute("ALTER TYPE application_status ADD VALUE IF NOT EXISTS 'awaiting_candidate'")
    op.execute("ALTER TYPE application_status ADD VALUE IF NOT EXISTS 'interview_evaluation'")
    op.execute("ALTER TYPE application_status ADD VALUE IF NOT EXISTS 'awaiting_final_decision'")

    op.create_table(
        "interviews",
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("application_id", sa.UUID(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "planning",
                "awaiting_plan_approval",
                "awaiting_answers",
                "evaluating",
                "awaiting_interviewer_review",
                "completed",
                name="interview_status",
            ),
            nullable=False,
        ),
        sa.Column("plan", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("application_id", name="uq_interviews_application"),
    )
    op.create_index(op.f("ix_interviews_organization_id"), "interviews", ["organization_id"])

    op.create_table(
        "interview_questions",
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("interview_id", sa.UUID(), nullable=False),
        sa.Column("round_no", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("targets_skill_id", sa.UUID(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["interview_id"], ["interviews.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["targets_skill_id"], ["skills.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_interview_questions_organization_id"),
        "interview_questions",
        ["organization_id"],
    )
    op.create_index(
        op.f("ix_interview_questions_interview_id"),
        "interview_questions",
        ["interview_id"],
    )

    op.create_table(
        "interview_answers",
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("question_id", sa.UUID(), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["question_id"], ["interview_questions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("question_id", name="uq_interview_answers_question"),
    )
    op.create_index(
        op.f("ix_interview_answers_organization_id"),
        "interview_answers",
        ["organization_id"],
    )

    op.create_table(
        "interview_feedback",
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("interview_id", sa.UUID(), nullable=False),
        sa.Column("ai_evaluation", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("final_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("interviewer_override", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("decided_by", sa.UUID(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["decided_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["interview_id"], ["interviews.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("interview_id", name="uq_interview_feedback_interview"),
    )
    op.create_index(
        op.f("ix_interview_feedback_organization_id"),
        "interview_feedback",
        ["organization_id"],
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_interview_feedback_organization_id"), table_name="interview_feedback")
    op.drop_table("interview_feedback")
    op.drop_index(op.f("ix_interview_answers_organization_id"), table_name="interview_answers")
    op.drop_table("interview_answers")
    op.drop_index(op.f("ix_interview_questions_interview_id"), table_name="interview_questions")
    op.drop_index(op.f("ix_interview_questions_organization_id"), table_name="interview_questions")
    op.drop_table("interview_questions")
    op.drop_index(op.f("ix_interviews_organization_id"), table_name="interviews")
    op.drop_table("interviews")
    op.execute("DROP TYPE IF EXISTS interview_status")
