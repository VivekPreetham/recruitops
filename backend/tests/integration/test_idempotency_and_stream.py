from sqlalchemy import func, select

from app.db.models import Evaluation, RecruiterDecision
from app.db.session import SessionLocal
from tests.helpers import API, auth_headers, register_recruiter
from tests.integration.test_evaluations import (
    _apply,
    _confirm,
    _install_eval_llm,
    _open_job,
)


def _setup(client, monkeypatch):
    _install_eval_llm(monkeypatch)
    recruiter, rh, job = _open_job(client)
    ch = _apply(client, "c@acme.com", "Skills: postgres Docker Python")
    app_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=ch).json()["id"]
    _confirm(job["id"], recruiter["organization_id"], recruiter["id"])
    return rh, ch, app_id


def test_evaluate_idempotency_key_replays_without_a_second_row(client, monkeypatch):
    rh, _, app_id = _setup(client, monkeypatch)
    headers = {**rh, "Idempotency-Key": "eval-1"}
    first = client.post(f"{API}/applications/{app_id}/evaluate", headers=headers)
    second = client.post(f"{API}/applications/{app_id}/evaluate", headers=headers)
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["final_score"] == second.json()["final_score"]
    with SessionLocal() as db:
        count = db.scalar(select(func.count()).select_from(Evaluation).where(Evaluation.application_id == app_id))
        assert count == 1


def test_decision_idempotency_key_replays(client, monkeypatch):
    rh, _, app_id = _setup(client, monkeypatch)
    client.post(f"{API}/applications/{app_id}/evaluate", headers=rh)
    headers = {**rh, "Idempotency-Key": "dec-1"}
    body = {"action": "advance", "notes": "ok"}
    first = client.post(f"{API}/applications/{app_id}/decision", headers=headers, json=body)
    second = client.post(f"{API}/applications/{app_id}/decision", headers=headers, json=body)
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()
    with SessionLocal() as db:
        count = db.scalar(
            select(func.count()).select_from(RecruiterDecision).where(RecruiterDecision.application_id == app_id)
        )
        assert count == 1


def test_idempotency_key_with_different_body_is_409(client, monkeypatch):
    rh, _, app_id = _setup(client, monkeypatch)
    client.post(f"{API}/applications/{app_id}/evaluate", headers=rh)
    headers = {**rh, "Idempotency-Key": "dec-mismatch"}
    client.post(
        f"{API}/applications/{app_id}/decision",
        headers=headers,
        json={"action": "advance"},
    )
    r = client.post(
        f"{API}/applications/{app_id}/decision",
        headers=headers,
        json={"action": "reject"},
    )
    assert r.status_code == 409


def test_sse_stream_replays_progress_then_interrupt(client, monkeypatch):
    rh, _, app_id = _setup(client, monkeypatch)
    client.post(f"{API}/applications/{app_id}/evaluate", headers=rh)
    r = client.get(f"{API}/workflows/{app_id}/stream", headers=rh)
    assert r.status_code == 200
    assert "text/event-stream" in r.headers["content-type"]
    text = r.text
    assert "event: progress" in text
    assert "candidate_evaluation" in text
    assert "apply_business_rules" in text
    assert "event: evaluation" in text
    assert "event: interrupt" in text
    assert "recruiter_decision" in text


def test_sse_stream_done_after_decision(client, monkeypatch):
    rh, _, app_id = _setup(client, monkeypatch)
    client.post(f"{API}/applications/{app_id}/evaluate", headers=rh)
    client.post(f"{API}/applications/{app_id}/decision", headers=rh, json={"action": "reject"})
    text = client.get(f"{API}/workflows/{app_id}/stream", headers=rh).text
    assert "event: decision" in text
    assert "event: done" in text
    assert "rejected" in text


def test_candidate_and_other_org_cannot_stream(client, monkeypatch):
    rh, ch, app_id = _setup(client, monkeypatch)
    client.post(f"{API}/applications/{app_id}/evaluate", headers=rh)
    assert client.get(f"{API}/workflows/{app_id}/stream", headers=ch).status_code == 403
    register_recruiter(client, "b@globex.com", "Globex")
    other = auth_headers(client, "b@globex.com")
    assert client.get(f"{API}/workflows/{app_id}/stream", headers=other).status_code == 404
