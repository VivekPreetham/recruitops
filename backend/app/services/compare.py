import uuid

from sqlalchemy.orm import Session

from app.core.errors import AppError, ForbiddenError, NotFoundError
from app.db.models import Candidate, User, UserRole
from app.db.repositories import applications as app_repo
from app.db.repositories import evaluations as eval_repo
from app.agents.compare import explain_comparison
from app.schemas.compare import CompareCandidate, CompareOut, DimensionDelta
from app.services import jobs as job_service


def _llm():
    return None


def dimension_deltas(candidates: list[CompareCandidate]) -> list[DimensionDelta]:
    keys: set[str] = set()
    for row in candidates:
        keys.update(row.dimensions)
    out: list[DimensionDelta] = []
    for dim in sorted(keys):
        scores = {str(row.application_id): float(row.dimensions.get(dim, 0)) for row in candidates}
        values = list(scores.values())
        out.append(
            DimensionDelta(
                dimension=dim,
                scores=scores,
                spread=round(max(values) - min(values), 2) if values else 0.0,
            )
        )
    return sorted(out, key=lambda d: d.spread, reverse=True)


def compare_applications(
    db: Session, user: User, job_id: uuid.UUID, application_ids: list[uuid.UUID]
) -> CompareOut:
    if user.role not in (UserRole.recruiter, UserRole.admin):
        raise ForbiddenError("Insufficient Permissions")
    job = job_service.get_job(db, user, job_id)
    rows: list[CompareCandidate] = []
    for app_id in application_ids:
        application = app_repo.get_by_id(db, user.organization_id, app_id)
        if application is None or application.job_id != job.id:
            raise NotFoundError("Application not found")
        evaluation = eval_repo.latest_for_application(db, user.organization_id, application.id)
        if evaluation is None:
            raise AppError("All applications must be evaluated before compare")
        candidate = db.get(Candidate, application.candidate_id)
        person = db.get(User, candidate.user_id) if candidate else None
        breakdown = evaluation.score_breakdown or {}
        dimensions = {k: float(v) for k, v in (breakdown.get("dimensions") or {}).items()}
        rows.append(
            CompareCandidate(
                application_id=application.id,
                candidate_id=application.candidate_id,
                candidate_name=person.full_name if person else "Unknown",
                status=application.status,
                pending_action=application.pending_action,
                evaluation_id=evaluation.id,
                final_score=float(evaluation.final_score or 0),
                outcome=evaluation.outcome,
                recommendation=evaluation.recommendation,
                evaluated_at=evaluation.created_at,
                score_breakdown=breakdown,
                dimensions=dimensions,
            )
        )
    rows.sort(key=lambda r: r.final_score, reverse=True)
    deltas = dimension_deltas(rows)
    explanation = explain_comparison(
        {
            "candidates": [
                {
                    "application_id": str(r.application_id),
                    "name": r.candidate_name,
                    "final_score": r.final_score,
                    "dimensions": r.dimensions,
                    "recommendation": r.recommendation,
                    "outcome": r.outcome,
                }
                for r in rows
            ],
            "deltas": [d.model_dump() for d in deltas],
        },
        llm=_llm(),
    )
    return CompareOut(job_id=job.id, candidates=rows, deltas=deltas, explanation=explanation)
