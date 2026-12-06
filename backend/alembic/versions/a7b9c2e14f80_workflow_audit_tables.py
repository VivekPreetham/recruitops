"""recruiter decisions events workflow runs

Revision ID: a7b9c2e14f80
Revises: e8c1d4a72b90
Create Date: 2026-12-06 18:44:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "a7b9c2e14f80"
down_revision: Union[str, Sequence[str], None] = "e8c1d4a72b90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "recruiter_decisions",
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("application_id", sa.UUID(), nullable=False),
        sa.Column("stage", sa.String(length=80), nullable=False),
        sa.Column("ai_recommendation", sa.String(length=80), nullable=True),
        sa.Column(
            "action",
            sa.Enum(
                "advance",
                "reject",
                "override_advance",
                "request_review",
                name="recruiter_decision_action",
            ),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("override_reason", sa.Text(), nullable=True),
        sa.Column("decided_by", sa.UUID(), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["decided_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_recruiter_decisions_organization_id"),
        "recruiter_decisions",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_recruiter_decisions_application_id"),
        "recruiter_decisions",
        ["application_id"],
        unique=False,
    )

    op.create_table(
        "recruitment_events",
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("application_id", sa.UUID(), nullable=False),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column(
            "actor_type",
            sa.Enum("user", "ai", "system", name="actor_type"),
            nullable=False,
        ),
        sa.Column("actor_id", sa.UUID(), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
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
    )
    op.create_index(
        op.f("ix_recruitment_events_organization_id"),
        "recruitment_events",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_recruitment_events_application_id"),
        "recruitment_events",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        "ix_recruitment_events_app_created",
        "recruitment_events",
        ["application_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "workflow_runs",
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("application_id", sa.UUID(), nullable=False),
        sa.Column("thread_id", sa.String(length=80), nullable=False),
        sa.Column("graph_name", sa.String(length=80), nullable=False),
        sa.Column(
            "status",
            sa.Enum("running", "paused", "succeeded", "failed", name="workflow_run_status"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("trace_id", sa.String(length=80), nullable=True),
        sa.Column("token_usage", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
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
    )
    op.create_index(
        op.f("ix_workflow_runs_organization_id"),
        "workflow_runs",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_workflow_runs_application_id"), "workflow_runs", ["application_id"], unique=False
    )
    op.create_index(op.f("ix_workflow_runs_thread_id"), "workflow_runs", ["thread_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_workflow_runs_thread_id"), table_name="workflow_runs")
    op.drop_index(op.f("ix_workflow_runs_application_id"), table_name="workflow_runs")
    op.drop_index(op.f("ix_workflow_runs_organization_id"), table_name="workflow_runs")
    op.drop_table("workflow_runs")
    op.drop_index("ix_recruitment_events_app_created", table_name="recruitment_events")
    op.drop_index(op.f("ix_recruitment_events_application_id"), table_name="recruitment_events")
    op.drop_index(op.f("ix_recruitment_events_organization_id"), table_name="recruitment_events")
    op.drop_table("recruitment_events")
    op.drop_index(op.f("ix_recruiter_decisions_application_id"), table_name="recruiter_decisions")
    op.drop_index(op.f("ix_recruiter_decisions_organization_id"), table_name="recruiter_decisions")
    op.drop_table("recruiter_decisions")
    op.execute("DROP TYPE IF EXISTS workflow_run_status")
    op.execute("DROP TYPE IF EXISTS actor_type")
    op.execute("DROP TYPE IF EXISTS recruiter_decision_action")
