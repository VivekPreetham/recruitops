from sqlalchemy import select

from app.db.models import RecruiterDecision, RecruitmentEvent, WorkflowRun, WorkflowRunStatus
from app.db.session import SessionLocal
from tests.helpers import API, auth_headers, register_recruiter
from tests.integration.test_evaluations import (
    _apply,
    _confirm,
    _install_eval_llm,
    _open_job,
)


def _evaluate(client, monkeypatch):
    _install_eval_llm(monkeypatch)
    recruiter, rh, job = _open_job(client)
    ch = _apply(client, "c@acme.com", "Skills: postgres Docker Python")
    app_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=ch).json()["id"]
    _confirm(job["id"], recruiter["organization_id"], recruiter["id"])
    body = client.post(f"{API}/applications/{app_id}/evaluate", headers=rh).json()
    return rh, ch, app_id, body


def test_recruiter_can_advance_and_audit_is_written(client, monkeypatch):
    rh, _, app_id, _ = _evaluate(client, monkeypatch)
    r = client.post(
        f"{API}/applications/{app_id}/decision",
        headers=rh,
        json={"action": "advance", "notes": "strong python"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["action"] == "advance"
    assert r.json()["final_status"] == "interview_planning"
    assert r.json()["pending_action"] == "approve_plan"
    app = client.get(f"{API}/applications/{app_id}", headers=rh).json()
    assert app["pending_action"] == "approve_plan"
    assert app["current_stage"] == "interview_planning"

    with SessionLocal() as db:
        decision = db.scalar(select(RecruiterDecision).where(RecruiterDecision.application_id == app_id))
        assert decision is not None
        assert decision.action.value == "advance"
        events = list(
            db.scalars(
                select(RecruitmentEvent.event_type).where(RecruitmentEvent.application_id == app_id)
            )
        )
        assert "evaluation_completed" in events
        assert "recruiter_decision" in events
        run = db.scalar(select(WorkflowRun).where(WorkflowRun.application_id == app_id))
        assert run.status == WorkflowRunStatus.paused


def test_decision_works_after_rebuilding_the_compiled_graph(client, monkeypatch):
    """API restart: new graph object, same InMemorySaver thread."""
    from langgraph.checkpoint.memory import InMemorySaver

    from app.orchestration.graphs.application import build_application_graph
    from app.services import evaluation as evaluation_service
    from tests.helpers import FakeLLM
    from tests.integration.test_evaluations import DRAFTS

    saver = InMemorySaver()
    llm = FakeLLM(DRAFTS)
    monkeypatch.setattr(
        evaluation_service, "_graph", lambda: build_application_graph(saver, llm=llm)
    )
    recruiter, rh, job = _open_job(client)
    ch = _apply(client, "c@acme.com", "Skills: postgres Docker Python")
    app_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=ch).json()["id"]
    _confirm(job["id"], recruiter["organization_id"], recruiter["id"])
    assert client.post(f"{API}/applications/{app_id}/evaluate", headers=rh).status_code == 200

    monkeypatch.setattr(
        evaluation_service, "_graph", lambda: build_application_graph(saver, llm=llm)
    )
    r = client.post(
        f"{API}/applications/{app_id}/decision",
        headers=rh,
        json={"action": "advance", "notes": "after rebuild"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["final_status"] == "interview_planning"


def test_recruiter_can_reject(client, monkeypatch):
    rh, _, app_id, _ = _evaluate(client, monkeypatch)
    r = client.post(
        f"{API}/applications/{app_id}/decision",
        headers=rh,
        json={"action": "reject", "notes": "not a fit"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "rejected"
    app = client.get(f"{API}/applications/{app_id}", headers=rh).json()
    assert app["status"] == "rejected"


def test_decision_without_evaluate_is_409(client, monkeypatch):
    _install_eval_llm(monkeypatch)
    recruiter, rh, job = _open_job(client)
    ch = _apply(client, "c@acme.com", "Skills: Python")
    app_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=ch).json()["id"]
    _confirm(job["id"], recruiter["organization_id"], recruiter["id"])
    r = client.post(
        f"{API}/applications/{app_id}/decision",
        headers=rh,
        json={"action": "advance"},
    )
    assert r.status_code == 409


def test_second_evaluate_while_paused_is_409(client, monkeypatch):
    rh, _, app_id, _ = _evaluate(client, monkeypatch)
    r = client.post(f"{API}/applications/{app_id}/evaluate", headers=rh)
    assert r.status_code == 409


def test_evaluate_writes_paused_workflow_run(client, monkeypatch):
    rh, _, app_id, _ = _evaluate(client, monkeypatch)
    with SessionLocal() as db:
        run = db.scalar(select(WorkflowRun).where(WorkflowRun.application_id == app_id))
        assert run.status == WorkflowRunStatus.paused
        assert run.graph_name == "application"


def test_candidate_cannot_decide(client, monkeypatch):
    rh, ch, app_id, _ = _evaluate(client, monkeypatch)
    r = client.post(
        f"{API}/applications/{app_id}/decision",
        headers=ch,
        json={"action": "advance"},
    )
    assert r.status_code == 403


def test_other_org_cannot_decide(client, monkeypatch):
    _, _, app_id, _ = _evaluate(client, monkeypatch)
    register_recruiter(client, "b@globex.com", "Globex")
    other = auth_headers(client, "b@globex.com")
    r = client.post(
        f"{API}/applications/{app_id}/decision",
        headers=other,
        json={"action": "advance"},
    )
    assert r.status_code == 404


def test_override_advance_without_reason_is_422(client, monkeypatch):
    rh, _, app_id, _ = _evaluate(client, monkeypatch)
    r = client.post(
        f"{API}/applications/{app_id}/decision",
        headers=rh,
        json={"action": "override_advance"},
    )
    assert r.status_code == 422
