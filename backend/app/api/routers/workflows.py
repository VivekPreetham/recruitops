import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.db.models import User, UserRole
from app.db.session import get_db
from app.services import workflows as workflow_service

router = APIRouter(prefix="/workflows", tags=["workflows"])


@router.get("/{application_id}/stream")
def stream_workflow(
    application_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.recruiter, UserRole.admin)),
):
    chunks = workflow_service.collect_progress(db, user, application_id)
    return StreamingResponse(
        iter(chunks),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )