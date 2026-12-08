from app.db.base import Base
from app.db.models import Interview, InterviewAnswer, InterviewFeedback, InterviewQuestion
from app.db.models.application import ApplicationStatus


def test_phase7_interview_tables_are_mapped():
    names = set(Base.metadata.tables)
    assert "interviews" in names
    assert "interview_questions" in names
    assert "interview_answers" in names
    assert "interview_feedback" in names
    for model in (Interview, InterviewQuestion, InterviewAnswer, InterviewFeedback):
        assert "organization_id" in model.__table__.c
    assert "uq_interviews_application" in {c.name for c in Interview.__table__.constraints}
    assert {s.value for s in ApplicationStatus} >= {
        "interview_planning",
        "awaiting_candidate",
        "interview_evaluation",
        "awaiting_final_decision",
    }
