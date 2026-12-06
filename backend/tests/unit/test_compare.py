import uuid
from datetime import UTC, datetime

from app.agents.compare import explain_comparison
from app.db.models import ApplicationStatus
from app.schemas.compare import CompareCandidate, CompareExplanation
from app.services.compare import dimension_deltas
from tests.helpers import FakeLLM

_AID_A = uuid.UUID("11111111-1111-1111-1111-111111111111")
_AID_B = uuid.UUID("22222222-2222-2222-2222-222222222222")
_WHEN = datetime(2026, 1, 1, tzinfo=UTC)


def test_explanation_schema_has_no_score_fields():
    names = set(CompareExplanation.model_fields)
    assert "final_score" not in names
    assert "score" not in names


def test_dimension_deltas_are_computed_in_code():
    rows = [
        CompareCandidate(
            application_id=_AID_A,
            candidate_id=_AID_A,
            candidate_name="A",
            status=ApplicationStatus.awaiting_recruiter_review,
            pending_action=None,
            evaluation_id=_AID_A,
            final_score=90,
            outcome="recruiter_review",
            recommendation="Match",
            evaluated_at=_WHEN,
            score_breakdown={},
            dimensions={"required_skills": 100.0, "education": 70.0},
        ),
        CompareCandidate(
            application_id=_AID_B,
            candidate_id=_AID_B,
            candidate_name="B",
            status=ApplicationStatus.needs_review,
            pending_action=None,
            evaluation_id=_AID_B,
            final_score=50,
            outcome="needs_review",
            recommendation="Weak Match",
            evaluated_at=_WHEN,
            score_breakdown={},
            dimensions={"required_skills": 50.0, "education": 70.0},
        ),
    ]
    deltas = {d.dimension: d for d in dimension_deltas(rows)}
    assert deltas["required_skills"].spread == 50.0
    assert deltas["education"].spread == 0.0


def test_compare_agent_uses_provided_deltas_not_a_score_field():
    drafted = CompareExplanation(summary="Required skills drive the gap.", notes=["skills"])
    llm = FakeLLM([drafted])
    out = explain_comparison({"deltas": [{"dimension": "required_skills", "spread": 50}]}, llm=llm)
    assert out.summary.startswith("Required")
    assert "invent" in llm.messages[0].content.lower()
