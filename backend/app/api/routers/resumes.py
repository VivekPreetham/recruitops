import uuid

from fastapi import APIRouter, Depends, File, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.core.config import get_settings
from app.core.errors import InvalidUploadError
from app.db.models import User, UserRole
from app.db.session import get_db
from app.schemas.resumes import ResumeOut
from app.services import resumes as resume_service
from app.worker.jobs import enqueue_parse

router = APIRouter(prefix="/resumes", tags=["resumes"])

CHUNK = 64 * 1024


async def _read_limited(file: UploadFile) -> bytes:
    limit = get_settings().upload_max_bytes
    buf = bytearray()
    while True:
        chunk = await file.read(CHUNK)
        if not chunk:
            break
        buf.extend(chunk)
        if len(buf) > limit:
            raise InvalidUploadError("File too large")
    return bytes(buf)


@router.post("", response_model=ResumeOut)
async def upload_resume(
    response: Response,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.candidate)),
):
    data = await _read_limited(file)
    resume, created = resume_service.upload(db, user, data)
    if created:
        await enqueue_parse(resume.id)
        db.refresh(resume)
        response.status_code = 202
    else:
        response.status_code = 200
    return resume_service.to_out(db, resume)


@router.get("/me", response_model=ResumeOut)
def my_resume(
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.candidate)),
):
    resume = resume_service.latest_resume(db, user)
    return resume_service.to_out(db, resume)


@router.get("/{resume_id}", response_model=ResumeOut)
def get_resume(
    resume_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    resume = resume_service.get_resume(db, user, resume_id)
    return resume_service.to_out(db, resume)


@router.get("/{resume_id}/download")
def download_resume(
    resume_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    resume, data = resume_service.download(db, user, resume_id)
    return Response(
        content=data,
        media_type=resume.mime,
        headers={"Content-Disposition": "attachment; filename=resume.pdf"},
    )
