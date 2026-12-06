from tests.helpers import API, auth_headers, register_recruiter
from tests.integration.test_evaluations import (
    _apply,
    _confirm,
    _install_eval_llm,
    _open_job,
)


def _two_evaluated(client, monkeypatch):
    _install_eval_llm(monkeypatch)
    recruiter, rh, job = _open_job(client)
    _confirm(job["id"], recruiter["organization_id"], recruiter["id"])
    jane = _apply(client, "jane@acme.com", "Skills: postgres Docker Python")
    john = _apply(client, "john@acme.com", "Skills: Python only")
    jane_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=jane).json()["id"]
    john_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=john).json()["id"]
    assert client.post(f"{API}/applications/{jane_id}/evaluate", headers=rh).status_code == 200
    assert client.post(f"{API}/applications/{john_id}/evaluate", headers=rh).status_code == 200
    return rh, jane, job, jane_id, john_id


def test_rankings_sort_by_score_desc(client, monkeypatch):
    rh, _, job, jane_id, john_id = _two_evaluated(client, monkeypatch)
    r = client.get(f"{API}/jobs/{job['id']}/rankings", headers=rh)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total"] == 2
    ids = [row["application_id"] for row in body["items"]]
    assert ids[0] == jane_id
    assert ids[1] == john_id
    assert body["items"][0]["final_score"] > body["items"][1]["final_score"]
    assert body["items"][0]["recommendation"]


def test_rankings_min_score_and_skill_filters(client, monkeypatch):
    rh, _, job, jane_id, john_id = _two_evaluated(client, monkeypatch)
    high = client.get(f"{API}/jobs/{job['id']}/rankings", headers=rh, params={"min_score": 90})
    assert high.json()["total"] == 1
    assert high.json()["items"][0]["application_id"] == jane_id

    docker = client.get(f"{API}/jobs/{job['id']}/rankings", headers=rh, params={"skill": "Docker"})
    assert docker.json()["total"] == 1
    assert docker.json()["items"][0]["application_id"] == jane_id

    python = client.get(f"{API}/jobs/{job['id']}/rankings", headers=rh, params={"skill": "Python"})
    assert python.json()["total"] == 2


def test_rankings_pagination(client, monkeypatch):
    rh, _, job, jane_id, _ = _two_evaluated(client, monkeypatch)
    r = client.get(
        f"{API}/jobs/{job['id']}/rankings",
        headers=rh,
        params={"page": 1, "size": 1, "sort": "score_desc"},
    )
    assert r.json()["total"] == 2
    assert len(r.json()["items"]) == 1
    assert r.json()["items"][0]["application_id"] == jane_id


def test_unevaluated_applications_are_omitted(client, monkeypatch):
    _install_eval_llm(monkeypatch)
    recruiter, rh, job = _open_job(client)
    _confirm(job["id"], recruiter["organization_id"], recruiter["id"])
    ch = _apply(client, "c@acme.com", "Skills: Python")
    client.post(f"{API}/jobs/{job['id']}/apply", headers=ch)
    r = client.get(f"{API}/jobs/{job['id']}/rankings", headers=rh)
    assert r.status_code == 200
    assert r.json()["total"] == 0


def test_candidate_cannot_see_rankings(client, monkeypatch):
    rh, ch, job, _, _ = _two_evaluated(client, monkeypatch)
    assert client.get(f"{API}/jobs/{job['id']}/rankings", headers=ch).status_code == 403


def test_other_org_cannot_see_rankings(client, monkeypatch):
    _, _, job, _, _ = _two_evaluated(client, monkeypatch)
    register_recruiter(client, "b@globex.com", "Globex")
    other = auth_headers(client, "b@globex.com")
    assert client.get(f"{API}/jobs/{job['id']}/rankings", headers=other).status_code == 404
