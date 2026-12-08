from sqlalchemy import select

from app.db.models import Organization
from app.db.session import SessionLocal

PASSWORD = "password123"
API = "/api/v1"


def interview_llm_drafts():
    from app.schemas.interview_outputs import (
        InterviewPlan,
        PlanRound,
        PlannedQuestion,
        RoundAnswerEval,
        RoundQuestions,
    )

    plan = InterviewPlan(
        summary="Cover skills and a project gap.",
        rounds=[
            PlanRound(round_no=1, focus="core skills", question_count=1),
            PlanRound(round_no=2, focus="recent project", question_count=1),
        ],
    )
    questions = RoundQuestions(
        round_no=1,
        questions=[
            PlannedQuestion(text="How have you used Python in production?", rationale="skill")
        ],
    )
    eval_round = RoundAnswerEval(
        round_no=1,
        overall="strong",
        depth="adequate",
        relevance="strong",
        evidence=[],
    )
    return {
        InterviewPlan: plan,
        RoundQuestions: questions,
        RoundAnswerEval: eval_round,
    }


class FakeLLM:
    """Scripted stand-in for a chat model.

    Pass a list for sequential replies (last item repeats), or a dict keyed by
    Pydantic schema class so parallel graph nodes each get the matching draft.
    """

    def __init__(self, results):
        self.results = results if isinstance(results, dict) else list(results)
        self.calls = 0
        self.messages = None

    def with_structured_output(self, schema, **kwargs):
        outer = self

        class _Bound:
            def invoke(self, messages):
                return outer._invoke(schema, messages)

        return _Bound()

    def _invoke(self, schema, messages):
        self.calls += 1
        self.messages = messages
        if isinstance(self.results, dict):
            item = self.results[schema]
        else:
            item = self.results.pop(0) if len(self.results) > 1 else self.results[0]
        if isinstance(item, Exception):
            raise item
        return item


def register_recruiter(client, email: str, org_name: str):
    r = client.post(
        f"{API}/auth/register/recruiter",
        json={
            "email": email,
            "password": PASSWORD,
            "full_name": "Test Recruiter",
            "organization_name": org_name,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def org_slug(org_name: str) -> str:
    with SessionLocal() as db:
        return db.scalar(select(Organization.slug).where(Organization.name == org_name))


def register_candidate(client, email: str, slug: str):
    r = client.post(
        f"{API}/auth/register/candidate",
        json={
            "email": email,
            "password": PASSWORD,
            "full_name": "Test Candidate",
            "org_slug": slug,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def auth_headers(client, email: str) -> dict:
    r = client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def pdf_with_text(text: str) -> bytes:
    """Minimal one-page PDF with Helvetica text that pypdf can extract."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 50 700 Td ({escaped}) Tj ET\n".encode("latin-1", "replace")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        b"4 0 obj << /Length %d >> stream\n" % len(stream) + stream + b"endstream\nendobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    body = b"".join(objs)
    xref_start = len(b"%PDF-1.4\n") + len(body)
    offsets = [0]
    pos = 0
    for obj in objs:
        offsets.append(len(b"%PDF-1.4\n") + pos)
        pos += len(obj)
    xref = b"xref\n0 6\n0000000000 65535 f \n"
    for off in offsets[1:]:
        xref += f"{off:010d} 00000 n \n".encode()
    trailer = (
        b"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n"
        + str(xref_start).encode()
        + b"\n%%EOF\n"
    )
    return b"%PDF-1.4\n" + body + xref + trailer


def create_job(client, headers, title="AI Engineer") -> dict:
    r = client.post(
        f"{API}/jobs",
        headers=headers,
        json={"title": title, "description": "Build RAG and agent systems."},
    )
    assert r.status_code == 201, r.text
    return r.json()