import hashlib
import uuid

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import InvalidUploadError, NotFoundError
from app.db.models import Candidate, CandidateProfile, Resume, ResumeStatus, User, UserRole
from app.db.repositories import candidates as candidate_repo
from app.db.repositories import profiles as profile_repo
from app.db.repositories import resumes as resume_repo
from app.agents.resume_semantics import try_extract_semantics
from app.infra.pdf import extract_text
from app.infra.storage import Storage, get_storage
from app.schemas.resumes import ProfileOut, ResumeOut
from app.services import skills as skill_service
from app.services.pii import redact_pii
from app.services.resume_extract import PARSER_VERSION, extract_fields, total_years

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
        status=ResumeStatus.processing,
    )
    db.add(resume)
    db.commit()
    return resume, True


def _parse_into_profile(db: Session, resume: Resume, data: bytes) -> None:
    try:
        text = extract_text(data)
        fields = extract_fields(text)
        candidate = db.get(Candidate, resume.candidate_id)
        account = db.get(User, candidate.user_id) if candidate else None
        redacted = redact_pii(
            text,
            emails=fields["emails"],
            phones=fields["phones"],
            names=[account.full_name] if account else [],
        )
        profile = CandidateProfile(
            organization_id=resume.organization_id,
            candidate_id=resume.candidate_id,
            resume_id=resume.id,
            parsed=fields,
            redacted_text=redacted,
            total_years=total_years(fields["date_ranges"]),
            parser_version=PARSER_VERSION,
        )
        db.add(profile)
        db.flush()
        names = skill_service.attach_to_profile(db, profile.id, resume.organization_id, text)
        semantic = try_extract_semantics(redacted)
        profile.parsed = {
            **fields,
            "skills": names,
            "summary": semantic.summary,
            "projects": [p.model_dump() for p in semantic.projects],
            "achievements": semantic.achievements,
            "education": semantic.education,
        }
        resume.status = ResumeStatus.parsed
        resume.error = None
    except Exception as exc:
        resume.status = ResumeStatus.failed
        resume.error = str(exc)[:500]


def to_out(db: Session, resume: Resume) -> ResumeOut:
    row = profile_repo.get_by_resume_id(db, resume.organization_id, resume.id)
    profile = None
    if row is not None:
        profile = ProfileOut(
            id=row.id,
            parsed=row.parsed,
            skills=skill_service.canonical_names_for_profile(db, row.id),
            redacted_text=row.redacted_text,
            total_years=row.total_years,
            parser_version=row.parser_version,
        )
    return ResumeOut(
        id=resume.id,
        organization_id=resume.organization_id,
        candidate_id=resume.candidate_id,
        sha256=resume.sha256,
        mime=resume.mime,
        size=resume.size,
        status=resume.status,
        error=resume.error,
        created_at=resume.created_at,
        profile=profile,
    )


def latest_resume(db: Session, user: User) -> Resume:
    candidate = _candidate_for(db, user)
    resume = resume_repo.latest_for_candidate(db, user.organization_id, candidate.id)
    if resume is None:
        raise NotFoundError("Resume not found")
    return resume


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
