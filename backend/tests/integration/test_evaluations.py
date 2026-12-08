from datetime import UTC, datetime

from app.db.models import JobRequirementsRecord
from app.db.session import SessionLocal
from langgraph.checkpoint.memory import InMemorySaver

from app.orchestration.graphs.application import build_application_graph
from app.schemas.evaluation_outputs import (
    EducationAnalysis,
    EvaluationResult,
    ExperienceAnalysis,
    ResumeAnalysis,
    SkillItem,
    SkillsAnalysis,
)
from app.services import evaluation as evaluation_service
from app.services import skills as skill_service
from tests.helpers import (
    API,
    FakeLLM,
    auth_headers,
    create_job,
    interview_llm_drafts,
    org_slug,
    pdf_with_text,
    register_candidate,
    register_recruiter,
)

DRAFTS = {
    ResumeAnalysis: ResumeAnalysis(
        completeness="adequate",
        career_progression="strong",
        project_alignment="adequate",
        evidence=[],
    ),
    SkillsAnalysis: SkillsAnalysis(
        items=[SkillItem(skill="Python", status="matched", evidence="Listed on resume")]
    ),
    ExperienceAnalysis: ExperienceAnalysis(
        overall="strong",
        responsibilities="strong",
        role_relevance="adequate",
        industry_relevance="weak",
        evidence=[],
    ),
    EducationAnalysis: EducationAnalysis(
        overall="adequate",
        degree_fit="adequate",
        field_fit="adequate",
        evidence=[],
    ),
    EvaluationResult: EvaluationResult(
        strengths=["Python"],
        weaknesses=[],
        risks=[],
        missing_requirements=[],
        recommendation="Match",
        confidence="medium",
    ),
}
DRAFTS = {**DRAFTS, **interview_llm_drafts()}

REQS = {
    "required_skills": ["Python", "PostgreSQL"],
    "preferred_skills": ["Docker"],
    "seniority": "junior",
}


def _open_job(client):
    recruiter = register_recruiter(client, "r@acme.com", "Acme")
    rh = auth_headers(client, "r@acme.com")
    job = create_job(client, rh)
    client.patch(f"{API}/jobs/{job['id']}", headers=rh, json={"status": "open"})
    return recruiter, rh, job


def _apply(client, email, text):
    register_candidate(client, email, org_slug("Acme"))
    ch = auth_headers(client, email)
    pdf = pdf_with_text(text)
    up = client.post(
        f"{API}/resumes",
        headers=ch,
        files={"file": ("cv.pdf", pdf, "application/pdf")},
    )
    assert up.status_code == 202, up.text
    return ch


def _confirm(job_id, org_id, user_id, data=REQS):
    with SessionLocal() as db:
        rec = JobRequirementsRecord(
            organization_id=org_id,
            job_id=job_id,
            version=1,
            data=data,
            confirmed_by=user_id,
            confirmed_at=datetime.now(UTC),
        )
        db.add(rec)
        db.flush()
        skill_service.link_job_requirements(db, rec, data)
        db.commit()


def _install_eval_llm(monkeypatch, drafts=None):
    llm = FakeLLM(drafts or DRAFTS)
    saver = InMemorySaver()
    monkeypatch.setattr(
        evaluation_service, "_graph", lambda: build_application_graph(saver, llm=llm)
    )
    return llm


def test_evaluate_persists_score_and_evidence(client, monkeypatch):
    _install_eval_llm(monkeypatch)
    recruiter, rh, job = _open_job(client)
    ch = _apply(client, "c@acme.com", "Skills: postgres Docker Python jane@example.com")
    app_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=ch).json()["id"]
    _confirm(job["id"], recruiter["organization_id"], recruiter["id"])

    r = client.post(f"{API}/applications/{app_id}/evaluate", headers=rh)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["final_score"] == 97.0
    assert body["outcome"] == "recruiter_review"
    assert body["recommendation"] == "Match"
    assert "final_score" not in body["llm_output"]["evaluation"]
    assert body["score_breakdown"]["dimensions"]["required_skills"] == 100.0
    assert body["evidence"]
    assert any(item["dimension"] == "skills" for item in body["evidence"])

    got = client.get(f"{API}/applications/{app_id}/evaluation", headers=rh)
    assert got.status_code == 200
    assert got.json()["id"] == body["id"]
    app = client.get(f"{API}/applications/{app_id}", headers=rh).json()
    assert app["status"] == "awaiting_recruiter_review"
    assert app["pending_action"] == "recruiter_decision"


def test_missing_required_skill_is_needs_review(client, monkeypatch):
    _install_eval_llm(monkeypatch)
    recruiter, rh, job = _open_job(client)
    ch = _apply(client, "c@acme.com", "Skills: Python only")
    app_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=ch).json()["id"]
    _confirm(job["id"], recruiter["organization_id"], recruiter["id"])

    body = client.post(f"{API}/applications/{app_id}/evaluate", headers=rh).json()
    assert body["outcome"] == "needs_review"
    app = client.get(f"{API}/applications/{app_id}", headers=rh).json()
    assert app["status"] == "needs_review"


def test_evaluate_requires_confirmed_requirements(client, monkeypatch):
    _install_eval_llm(monkeypatch)
    _, rh, job = _open_job(client)
    ch = _apply(client, "c@acme.com", "Skills: Python PostgreSQL")
    app_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=ch).json()["id"]
    r = client.post(f"{API}/applications/{app_id}/evaluate", headers=rh)
    assert r.status_code == 409


def test_candidate_cannot_evaluate(client, monkeypatch):
    _install_eval_llm(monkeypatch)
    recruiter, rh, job = _open_job(client)
    ch = _apply(client, "c@acme.com", "Skills: Python")
    app_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=ch).json()["id"]
    _confirm(job["id"], recruiter["organization_id"], recruiter["id"])
    assert client.post(f"{API}/applications/{app_id}/evaluate", headers=ch).status_code == 403
    assert client.get(f"{API}/applications/{app_id}/evaluation", headers=ch).status_code == 403


def test_other_org_cannot_evaluate(client, monkeypatch):
    _install_eval_llm(monkeypatch)
    recruiter, rh, job = _open_job(client)
    ch = _apply(client, "c@acme.com", "Skills: Python")
    app_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=ch).json()["id"]
    _confirm(job["id"], recruiter["organization_id"], recruiter["id"])
    register_recruiter(client, "b@globex.com", "Globex")
    other = auth_headers(client, "b@globex.com")
    assert client.post(f"{API}/applications/{app_id}/evaluate", headers=other).status_code == 404
    assert client.get(f"{API}/applications/{app_id}/evaluation", headers=other).status_code == 404


def test_bias_swap_different_names_same_score(client, monkeypatch):
    _install_eval_llm(monkeypatch)
    recruiter, rh, job = _open_job(client)
    _confirm(job["id"], recruiter["organization_id"], recruiter["id"])
    jane = _apply(client, "jane@acme.com", "Jane Doe Gender: female Skills: postgres Docker Python")
    john = _apply(client, "john@acme.com", "John Smith Gender: male Skills: postgres Docker Python")
    jane_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=jane).json()["id"]
    john_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=john).json()["id"]

    a = client.post(f"{API}/applications/{jane_id}/evaluate", headers=rh).json()
    b = client.post(f"{API}/applications/{john_id}/evaluate", headers=rh).json()
    assert a["final_score"] == b["final_score"]
    assert a["score_breakdown"] == b["score_breakdown"]
    assert a["outcome"] == b["outcome"]
