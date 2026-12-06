import uuid
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError
from app.db.models import (
    Application,
    Candidate,
    CandidateProfile,
    CandidateSkill,
    Evaluation,
    Skill,
    User,
    UserRole,
)
from app.schemas.rankings import RankingRow
from app.services import jobs as job_service

Sort = Literal["score_desc", "score_asc", "created_at"]


def list_rankings(
    db: Session,
    user: User,
    job_id: uuid.UUID,
    *,
    min_score: float | None,
    skill: str | None,
    sort: Sort,
    page: int,
    size: int,
) -> tuple[list[RankingRow], int]:
    if user.role not in (UserRole.recruiter, UserRole.admin):
        raise ForbiddenError("Insufficient Permissions")
    job = job_service.get_job(db, user, job_id)

    latest = (
        select(
            Evaluation.id.label("evaluation_id"),
            func.row_number()
            .over(
                partition_by=Evaluation.application_id,
                order_by=Evaluation.created_at.desc(),
            )
            .label("rn"),
        )
        .where(Evaluation.organization_id == user.organization_id)
        .subquery()
    )

    q = (
        select(Application, Evaluation, User)
        .join(latest, latest.c.evaluation_id == Evaluation.id)
        .join(Application, Application.id == Evaluation.application_id)
        .join(Candidate, Candidate.id == Application.candidate_id)
        .join(User, User.id == Candidate.user_id)
        .where(
            Application.organization_id == user.organization_id,
            Application.job_id == job.id,
            latest.c.rn == 1,
        )
    )
    if min_score is not None:
        q = q.where(Evaluation.final_score >= min_score)
    if skill:
        has_skill = (
            select(CandidateSkill.id)
            .join(CandidateProfile, CandidateProfile.id == CandidateSkill.profile_id)
            .join(Skill, Skill.id == CandidateSkill.skill_id)
            .where(
                CandidateProfile.candidate_id == Application.candidate_id,
                func.lower(Skill.canonical_name) == skill.strip().lower(),
            )
            .exists()
        )
        q = q.where(has_skill)

    if sort == "score_asc":
        q = q.order_by(Evaluation.final_score.asc(), Application.created_at.desc())
    elif sort == "created_at":
        q = q.order_by(Application.created_at.desc())
    else:
        q = q.order_by(Evaluation.final_score.desc(), Application.created_at.desc())

    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.execute(q.offset((page - 1) * size).limit(size)).all()
    items = [
        RankingRow(
            application_id=application.id,
            candidate_id=application.candidate_id,
            candidate_name=user_row.full_name,
            status=application.status,
            pending_action=application.pending_action,
            evaluation_id=evaluation.id,
            final_score=float(evaluation.final_score or 0),
            outcome=evaluation.outcome,
            recommendation=evaluation.recommendation,
            evaluated_at=evaluation.created_at,
        )
        for application, evaluation, user_row in rows
    ]
    return items, total
