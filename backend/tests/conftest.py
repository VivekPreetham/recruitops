import os

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.core.config import get_settings

# --- point the app at the TEST database before anything creates an engine ---
_real = make_url(get_settings().database_url)
os.environ["DATABASE_URL"] = _real.set(database=f"{_real.database}_test").render_as_string(
    hide_password=False
)
get_settings.cache_clear()

import app.db.models  # noqa: E402,F401
from app.db.base import Base  # noqa: E402
from app.db.session import engine  # noqa: E402
from app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _schema():
    # safety net: never wipe a non-test database
    assert engine.url.database.endswith("_test"), "Refusing to run tests on non-test DB"
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(autouse=True)
def _tmp_storage(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _clean_tables():
    yield
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE idempotency_keys, interview_feedback, interview_answers, "
                "interview_questions, interviews, recruitment_events, recruiter_decisions, workflow_runs, "
                "evaluation_evidence, evaluations, scoring_configs, applications, "
                "job_requirement_skills, candidate_skills, candidate_profiles, "
                "resumes, skill_aliases, skills, candidates, job_requirements, "
                "refresh_tokens, jobs, users, organizations "
                "RESTART IDENTITY CASCADE"
            )
        )


@pytest.fixture(autouse=True)
def _inline_resume_jobs(monkeypatch):
    """Tests do not run an ARQ worker; parse in-process after enqueue."""

    async def _run(resume_id):
        from app.worker.jobs import run_parse_job

        run_parse_job(resume_id)

    monkeypatch.setattr("app.worker.jobs.enqueue_parse", _run)
    monkeypatch.setattr("app.api.routers.resumes.enqueue_parse", _run)


@pytest.fixture(autouse=True)
def _fake_resume_llm(monkeypatch):
    """Resume parse must not call the real provider in tests."""
    from app.schemas.resume_semantics import SemanticResume
    from tests.helpers import FakeLLM

    llm = FakeLLM([SemanticResume()])
    monkeypatch.setattr("app.agents.resume_semantics.get_llm", lambda: llm)
    return llm


@pytest.fixture
def client():
    return TestClient(app)