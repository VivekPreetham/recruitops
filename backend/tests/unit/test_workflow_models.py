from app.db.base import Base
from app.db.models import RecruiterDecision, RecruitmentEvent, WorkflowRun


def test_phase5_audit_tables_are_mapped():
    names = set(Base.metadata.tables)
    assert "recruiter_decisions" in names
    assert "recruitment_events" in names
    assert "workflow_runs" in names
    assert RecruiterDecision.__tablename__ == "recruiter_decisions"
    assert RecruitmentEvent.__tablename__ == "recruitment_events"
    assert WorkflowRun.__tablename__ == "workflow_runs"
    assert "organization_id" in RecruiterDecision.__table__.c
    assert "organization_id" in RecruitmentEvent.__table__.c
    assert "organization_id" in WorkflowRun.__table__.c
