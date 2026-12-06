"""applications scoring evaluations

Revision ID: e8c1d4a72b90
Revises: d4f8a1b90c21
Create Date: 2026-12-06 15:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "e8c1d4a72b90"
down_revision: Union[str, Sequence[str], None] = "d4f8a1b90c21"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "applications",
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("job_id", sa.UUID(), nullable=False),
        sa.Column("candidate_id", sa.UUID(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "submitted",
                "processing",
                "awaiting_recruiter_review",
                "needs_review",
                "rejected",
                "hired",
                "failed",
                name="application_status",
            ),
            nullable=False,
        ),
        sa.Column("current_stage", sa.String(length=80), nullable=False),
        sa.Column("pending_action", sa.String(length=80), nullable=True),
        sa.Column("thread_id", sa.String(length=80), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["candidate_id"], ["candidates.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id", "candidate_id", name="uq_applications_job_candidate"),
        sa.UniqueConstraint("thread_id"),
    )
    op.create_index(
        op.f("ix_applications_organization_id"), "applications", ["organization_id"], unique=False
    )
    op.create_index(
        op.f("ix_applications_candidate_id"), "applications", ["candidate_id"], unique=False
    )
    op.create_index("ix_applications_job_status", "applications", ["job_id", "status"], unique=False)

    op.create_table(
        "scoring_configs",
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("job_id", sa.UUID(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("weights", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("thresholds", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "organization_id", "job_id", "version", name="uq_scoring_configs_org_job_version"
        ),
    )
    op.create_index(
        op.f("ix_scoring_configs_organization_id"),
        "scoring_configs",
        ["organization_id"],
        unique=False,
    )

    op.create_table(
        "evaluations",
        sa.Column("application_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("requirements_version", sa.Integer(), nullable=False),
        sa.Column("scoring_config_version", sa.String(length=40), nullable=False),
        sa.Column("llm_output", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("score_breakdown", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("final_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("recommendation", sa.String(length=40), nullable=False),
        sa.Column("outcome", sa.String(length=40), nullable=False),
        sa.Column("model", sa.String(length=80), nullable=True),
        sa.Column("is_replay", sa.Boolean(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "final_score IS NULL OR (final_score >= 0 AND final_score <= 100)",
            name="ck_evaluations_score",
        ),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_evaluations_application_id"), "evaluations", ["application_id"], unique=False
    )
    op.create_index(
        op.f("ix_evaluations_organization_id"), "evaluations", ["organization_id"], unique=False
    )

    op.create_table(
        "evaluation_evidence",
        sa.Column("evaluation_id", sa.UUID(), nullable=False),
        sa.Column("dimension", sa.String(length=80), nullable=False),
        sa.Column("claim", sa.Text(), nullable=False),
        sa.Column("evidence_text", sa.Text(), nullable=False),
        sa.Column("source_ref", sa.String(length=200), nullable=True),
        sa.Column("impact", sa.String(length=40), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["evaluation_id"], ["evaluations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_evaluation_evidence_evaluation_id"),
        "evaluation_evidence",
        ["evaluation_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_evaluation_evidence_evaluation_id"), table_name="evaluation_evidence")
    op.drop_table("evaluation_evidence")
    op.drop_index(op.f("ix_evaluations_organization_id"), table_name="evaluations")
    op.drop_index(op.f("ix_evaluations_application_id"), table_name="evaluations")
    op.drop_table("evaluations")
    op.drop_index(op.f("ix_scoring_configs_organization_id"), table_name="scoring_configs")
    op.drop_table("scoring_configs")
    op.drop_index("ix_applications_job_status", table_name="applications")
    op.drop_index(op.f("ix_applications_candidate_id"), table_name="applications")
    op.drop_index(op.f("ix_applications_organization_id"), table_name="applications")
    op.drop_table("applications")
    op.execute("DROP TYPE IF EXISTS application_status")
