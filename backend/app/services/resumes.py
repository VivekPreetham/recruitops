import hashlib
import uuid

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import InvalidUploadError, NotFoundError
from app.db.models import Candidate, Resume, ResumeStatus, User, UserRole
from app.db.repositories import candidates as candidate_repo
from app.db.repositories import resumes as resume_repo
from app.infra.storage import Storage, get_storage

PDF_MAGIC = b"%PDF"
PDF_MIME = "application/pdf"


def _candidate_for(db: Session, user: User) -> Candidate:
    candidate = candidate_repo.get_by_user_id(db, user.organization_id, user.id)
    if candidate is None:
        raise NotFoundError("Candidate profile not found")
    return candidate


def _validate_pdf(data: bytes) -> None:
    s = get_settings()
    if not data:
        raise InvalidUploadError("Empty file")
    if len(data) > s.upload_max_bytes:
        raise InvalidUploadError("File too large")
    if not data.startswith(PDF_MAGIC):
        raise InvalidUploadError("Only PDF resumes are accepted")


def upload(
    db: Session,
    user: User,
    data: bytes,
    storage: Storage | None = None,
) -> tuple[Resume, bool]:
    candidate = _candidate_for(db, user)
    _validate_pdf(data)
    digest = hashlib.sha256(data).hexdigest()

    existing = resume_repo.get_by_hash(db, candidate.id, digest)
    if existing is not None:
        return existing, False

    storage = storage or get_storage()
    key = f"{candidate.organization_id}/{candidate.id}/{uuid.uuid4().hex}.pdf"
    storage.save_file(key, data)

    resume = Resume(
        organization_id=candidate.organization_id,
        candidate_id=candidate.id,
        storage_key=key,
        sha256=digest,
        mime=PDF_MIME,
        size=len(data),
        status=ResumeStatus.uploaded,
    )
    db.add(resume)
    db.commit()
    return resume, True


def get_resume(db: Session, user: User, resume_id: uuid.UUID) -> Resume:
    resume = resume_repo.get_by_id(db, user.organization_id, resume_id)
    if resume is None:
        raise NotFoundError("Resume not found")
    if user.role == UserRole.candidate:
        candidate = _candidate_for(db, user)
        if resume.candidate_id != candidate.id:
            raise NotFoundError("Resume not found")
    return resume


def download(
    db: Session,
    user: User,
    resume_id: uuid.UUID,
    storage: Storage | None = None,
) -> tuple[Resume, bytes]:
    resume = get_resume(db, user, resume_id)
    storage = storage or get_storage()
    return resume, storage.get_file(resume.storage_key)
