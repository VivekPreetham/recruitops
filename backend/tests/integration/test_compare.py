from app.schemas.compare import CompareExplanation
from app.services import compare as compare_service
from tests.helpers import API, FakeLLM, auth_headers, register_recruiter
from tests.integration.test_evaluations import (
    _apply,
    _confirm,
    _install_eval_llm,
    _open_job,
)


def _two_apps(client, monkeypatch):
    _install_eval_llm(monkeypatch)
    drafted = CompareExplanation(summary="Python vs missing Postgres.", notes=["required_skills"])
    monkeypatch.setattr(compare_service, "_llm", lambda: FakeLLM([drafted]))
    recruiter, rh, job = _open_job(client)
    _confirm(job["id"], recruiter["organization_id"], recruiter["id"])
    jane = _apply(client, "jane@acme.com", "Skills: postgres Docker Python")
    john = _apply(client, "john@acme.com", "Skills: Python only")
    jane_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=jane).json()["id"]
    john_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=john).json()["id"]
    client.post(f"{API}/applications/{jane_id}/evaluate", headers=rh)
    client.post(f"{API}/applications/{john_id}/evaluate", headers=rh)
    return rh, jane, job, jane_id, john_id


def test_compare_returns_code_deltas_and_llm_explanation(client, monkeypatch):
    rh, _, job, jane_id, john_id = _two_apps(client, monkeypatch)
    r = client.post(
        f"{API}/jobs/{job['id']}/compare",
        headers=rh,
        json={"application_ids": [john_id, jane_id]},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["candidates"][0]["application_id"] == jane_id
    assert body["candidates"][0]["final_score"] > body["candidates"][1]["final_score"]
    dims = {d["dimension"]: d for d in body["deltas"]}
    assert "required_skills" in dims
    assert dims["required_skills"]["spread"] > 0
    assert "final_score" not in body["explanation"]
    assert body["explanation"]["summary"]
    assert body["source"] == "code_deltas_plus_llm"


def test_compare_requires_two_to_five_ids(client, monkeypatch):
    rh, _, job, jane_id, _ = _two_apps(client, monkeypatch)
    too_few = client.post(
        f"{API}/jobs/{job['id']}/compare",
        headers=rh,
        json={"application_ids": [jane_id]},
    )
    assert too_few.status_code == 422
    dup = client.post(
        f"{API}/jobs/{job['id']}/compare",
        headers=rh,
        json={"application_ids": [jane_id, jane_id]},
    )
    assert dup.status_code == 422


def test_compare_unevaluated_is_400(client, monkeypatch):
    _install_eval_llm(monkeypatch)
    monkeypatch.setattr(
        compare_service, "_llm", lambda: FakeLLM([CompareExplanation(summary="x", notes=[])])
    )
    recruiter, rh, job = _open_job(client)
    _confirm(job["id"], recruiter["organization_id"], recruiter["id"])
    a = _apply(client, "a@acme.com", "Skills: Python")
    b = _apply(client, "b@acme.com", "Skills: Python")
    a_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=a).json()["id"]
    b_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=b).json()["id"]
    r = client.post(
        f"{API}/jobs/{job['id']}/compare",
        headers=rh,
        json={"application_ids": [a_id, b_id]},
    )
    assert r.status_code == 400


def test_candidate_cannot_compare(client, monkeypatch):
    rh, ch, job, jane_id, john_id = _two_apps(client, monkeypatch)
    r = client.post(
        f"{API}/jobs/{job['id']}/compare",
        headers=ch,
        json={"application_ids": [jane_id, john_id]},
    )
    assert r.status_code == 403


def test_other_org_cannot_compare(client, monkeypatch):
    _, _, job, jane_id, john_id = _two_apps(client, monkeypatch)
    register_recruiter(client, "b@globex.com", "Globex")
    other = auth_headers(client, "b@globex.com")
    r = client.post(
        f"{API}/jobs/{job['id']}/compare",
        headers=other,
        json={"application_ids": [jane_id, john_id]},
    )
    assert r.status_code == 404
