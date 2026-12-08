from tests.helpers import API
from tests.integration.test_decisions import _evaluate


def test_interview_flow_to_hire(client, monkeypatch):
    rh, ch, app_id, _ = _evaluate(client, monkeypatch)
    advanced = client.post(
        f"{API}/applications/{app_id}/decision",
        headers=rh,
        json={"action": "advance", "notes": "screen passed"},
    )
    assert advanced.status_code == 200, advanced.text
    assert advanced.json()["pending_action"] == "approve_plan"

    approved = client.post(
        f"{API}/applications/{app_id}/interview/plan/approve",
        headers=rh,
        json={},
    )
    assert approved.status_code == 200, approved.text
    body = approved.json()
    assert body["questions"]
    assert body["pending_action"] == "await_answers"

    answers = [
        {"question_id": q["id"], "answer_text": "I used Python in production with Postgres."}
        for q in body["questions"]
    ]
    submitted = client.post(
        f"{API}/applications/{app_id}/interview/answers",
        headers=ch,
        json={"answers": answers},
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["pending_action"] == "interviewer_review"
    assert submitted.json()["final_score"] is None

    staff_view = client.get(f"{API}/applications/{app_id}/interview", headers=rh)
    assert staff_view.status_code == 200
    assert staff_view.json()["final_score"] == 100.0

    reviewed = client.post(
        f"{API}/applications/{app_id}/interview/feedback/decision",
        headers=rh,
        json={"action": "confirm"},
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["pending_action"] == "final_decision"

    hired = client.post(
        f"{API}/applications/{app_id}/decision",
        headers=rh,
        json={"action": "hire", "notes": "offer"},
    )
    assert hired.status_code == 200, hired.text
    assert hired.json()["final_status"] == "hired"
    assert hired.json()["status"] == "hired"


def test_candidate_cannot_approve_plan(client, monkeypatch):
    rh, ch, app_id, _ = _evaluate(client, monkeypatch)
    client.post(
        f"{API}/applications/{app_id}/decision",
        headers=rh,
        json={"action": "advance"},
    )
    r = client.post(
        f"{API}/applications/{app_id}/interview/plan/approve",
        headers=ch,
        json={},
    )
    assert r.status_code == 403
