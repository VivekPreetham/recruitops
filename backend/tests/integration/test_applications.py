from tests.helpers import (
    API,
    auth_headers,
    create_job,
    org_slug,
    pdf_with_text,
    register_candidate,
    register_recruiter,
)

PDF = pdf_with_text("Skills: postgres Docker Python jane@example.com")


def _open_job(client):
    register_recruiter(client, "r@acme.com", "Acme")
    rh = auth_headers(client, "r@acme.com")
    job = create_job(client, rh)
    client.patch(f"{API}/jobs/{job['id']}", headers=rh, json={"status": "open"})
    return rh, job


def _candidate_with_resume(client, email="c@acme.com"):
    register_candidate(client, email, org_slug("Acme"))
    ch = auth_headers(client, email)
    up = client.post(
        f"{API}/resumes",
        headers=ch,
        files={"file": ("cv.pdf", PDF, "application/pdf")},
    )
    assert up.status_code == 202, up.text
    return ch


def test_candidate_applies_to_open_job(client):
    rh, job = _open_job(client)
    ch = _candidate_with_resume(client)
    r = client.post(f"{API}/jobs/{job['id']}/apply", headers=ch)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "submitted"
    assert body["job_id"] == job["id"]
    assert body["thread_id"] == f"app:{body['id']}"

    mine = client.get(f"{API}/me/applications", headers=ch).json()
    assert mine["total"] == 1
    assert client.get(f"{API}/applications/{body['id']}", headers=rh).status_code == 200


def test_cannot_apply_twice(client):
    _, job = _open_job(client)
    ch = _candidate_with_resume(client)
    assert client.post(f"{API}/jobs/{job['id']}/apply", headers=ch).status_code == 201
    r = client.post(f"{API}/jobs/{job['id']}/apply", headers=ch)
    assert r.status_code == 409


def test_apply_requires_parsed_resume(client):
    _, job = _open_job(client)
    register_candidate(client, "c@acme.com", org_slug("Acme"))
    ch = auth_headers(client, "c@acme.com")
    r = client.post(f"{API}/jobs/{job['id']}/apply", headers=ch)
    assert r.status_code == 400


def test_cannot_apply_to_draft_job(client):
    register_recruiter(client, "r@acme.com", "Acme")
    rh = auth_headers(client, "r@acme.com")
    job = create_job(client, rh)
    ch = _candidate_with_resume(client)
    assert client.post(f"{API}/jobs/{job['id']}/apply", headers=ch).status_code == 404


def test_recruiter_cannot_apply(client):
    rh, job = _open_job(client)
    assert client.post(f"{API}/jobs/{job['id']}/apply", headers=rh).status_code == 403


def test_other_org_cannot_see_application(client):
    _, job = _open_job(client)
    ch = _candidate_with_resume(client)
    app_id = client.post(f"{API}/jobs/{job['id']}/apply", headers=ch).json()["id"]
    register_recruiter(client, "b@globex.com", "Globex")
    other = auth_headers(client, "b@globex.com")
    assert client.get(f"{API}/applications/{app_id}", headers=other).status_code == 404
