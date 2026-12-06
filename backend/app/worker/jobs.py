import uuid

from arq.connections import ArqRedis, RedisSettings, create_pool

from app.core.config import get_settings
from app.db.models import Resume, ResumeStatus
from app.db.repositories import profiles as profile_repo
from app.db.session import SessionLocal
from app.infra.storage import get_storage
from app.services.resumes import _parse_into_profile


def redis_settings() -> RedisSettings:
    return RedisSettings.from_dsn(get_settings().redis_url)


def run_parse_job(resume_id: uuid.UUID) -> None:
    db = SessionLocal()
    try:
        resume = db.get(Resume, resume_id)
        if resume is None or resume.status == ResumeStatus.parsed:
            return
        if profile_repo.get_by_resume_id(db, resume.organization_id, resume.id):
            resume.status = ResumeStatus.parsed
            db.commit()
            return
        data = get_storage().get_file(resume.storage_key)
        _parse_into_profile(db, resume, data)
        db.commit()
    except Exception as exc:
        db.rollback()
        resume = db.get(Resume, resume_id)
        if resume is not None:
            resume.status = ResumeStatus.failed
            resume.error = str(exc)[:500]
            db.commit()
        raise
    finally:
        db.close()


async def parse_resume(ctx: dict, resume_id: str) -> None:
    run_parse_job(uuid.UUID(resume_id))


async def enqueue_parse(resume_id: uuid.UUID) -> None:
    redis: ArqRedis = await create_pool(redis_settings())
    try:
        await redis.enqueue_job(
            "parse_resume",
            str(resume_id),
            _job_id=f"parse-resume-{resume_id}",
        )
    finally:
        await redis.aclose()
