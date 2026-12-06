import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Evaluation, EvaluationEvidence, JobRequirementsRecord


def latest_requirements(
    db: Session, org_id: uuid.UUID, job_id: uuid.UUID
) -> JobRequirementsRecord | None:
    latest = db.scalar(
        select(func.max(JobRequirementsRecord.version)).where(
            JobRequirementsRecord.organization_id == org_id,
            JobRequirementsRecord.job_id == job_id,
        )
    )
    if not latest:
        return None
    return db.scalar(
        select(JobRequirementsRecord).where(
            JobRequirementsRecord.organization_id == org_id,
            JobRequirementsRecord.job_id == job_id,
            JobRequirementsRecord.version == latest,
        )
    )


def latest_for_application(
    db: Session, org_id: uuid.UUID, application_id: uuid.UUID
) -> Evaluation | None:
    return db.scalar(
        select(Evaluation)
        .where(
            Evaluation.organization_id == org_id,
            Evaluation.application_id == application_id,
        )
        .order_by(Evaluation.created_at.desc())
    )


def evidence_for(db: Session, evaluation_id: uuid.UUID) -> list[EvaluationEvidence]:
    return list(
        db.scalars(
            select(EvaluationEvidence)
            .where(EvaluationEvidence.evaluation_id == evaluation_id)
            .order_by(EvaluationEvidence.created_at)
        )
    )
