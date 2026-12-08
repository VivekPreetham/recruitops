import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app.orchestration.graphs.application import build_application_graph
from app.schemas.evaluation_outputs import (
    EducationAnalysis,
    EvaluationResult,
    ExperienceAnalysis,
    ResumeAnalysis,
    SkillItem,
    SkillsAnalysis,
)
from tests.helpers import FakeLLM, interview_llm_drafts

DRAFTS = {
    ResumeAnalysis: ResumeAnalysis(
        completeness="adequate",
        career_progression="strong",
        project_alignment="adequate",
        evidence=[],
    ),
    SkillsAnalysis: SkillsAnalysis(
        items=[SkillItem(skill="Python", status="matched", evidence="Listed")]
    ),
    ExperienceAnalysis: ExperienceAnalysis(
        overall="strong",
        responsibilities="strong",
        role_relevance="adequate",
        industry_relevance="weak",
        evidence=[],
    ),
    EducationAnalysis: EducationAnalysis(
        overall="adequate",
        degree_fit="adequate",
        field_fit="adequate",
        evidence=[],
    ),
    EvaluationResult: EvaluationResult(
        strengths=["Python"],
        weaknesses=[],
        risks=[],
        missing_requirements=[],
        recommendation="Match",
        confidence="medium",
    ),
}
DRAFTS = {**DRAFTS, **interview_llm_drafts()}

WEAK_DRAFTS = {
    **DRAFTS,
    ExperienceAnalysis: ExperienceAnalysis(
        overall="none",
        responsibilities="none",
        role_relevance="none",
        industry_relevance="none",
        evidence=[],
    ),
    EducationAnalysis: EducationAnalysis(
        overall="none",
        degree_fit="none",
        field_fit="none",
        evidence=[],
    ),
}


def _run(drafts, payload, thread="app:t1"):
    graph = build_application_graph(InMemorySaver(), llm=FakeLLM(drafts))
    config = {"configurable": {"thread_id": thread}}
    graph.invoke(payload, config)
    return graph, config, graph.get_state(config)


def test_high_match_pauses_for_recruiter():
    graph, config, snap = _run(
        DRAFTS,
        {
            "redacted_resume": "Python and PostgreSQL at Acme.",
            "required_skills": ["Python", "PostgreSQL"],
            "preferred_skills": ["Docker"],
            "candidate_skills": ["Python", "PostgreSQL", "Docker"],
            "job_requirements": {},
        },
    )
    assert snap.next == ("recruiter_decision",)
    assert snap.values["outcome"] == "recruiter_review"
    assert snap.values["route_label"] == "recruiter_review"
    assert snap.values["pending_action"] == "recruiter_decision"
    assert snap.values["score_breakdown"]["final_score"] == 97.0
    assert "final_score" not in snap.values["evaluation"]

    graph.invoke(Command(resume={"action": "advance", "notes": "ok"}), config)
    paused = graph.get_state(config)
    assert paused.next == ("approve_plan",)
    assert paused.values["pending_action"] == "approve_plan"
    assert paused.values["recruiter_decision"]["action"] == "advance"
    assert "final_status" not in paused.values or paused.values.get("final_status") in (None, "")


def test_missing_required_skill_is_needs_review_but_still_pauses():
    _, _, snap = _run(
        DRAFTS,
        {
            "redacted_resume": "Python only.",
            "required_skills": ["Python", "PostgreSQL"],
            "preferred_skills": [],
            "candidate_skills": ["Python"],
            "job_requirements": {},
        },
        thread="app:t2",
    )
    assert snap.next == ("recruiter_decision",)
    assert snap.values["outcome"] == "needs_review"
    assert snap.values["route_label"] == "needs_review"


def test_low_score_is_reject_recommended_but_still_pauses():
    graph, config, snap = _run(
        WEAK_DRAFTS,
        {
            "redacted_resume": "Python listed, nothing else.",
            "required_skills": ["Python"],
            "preferred_skills": ["Docker"],
            "candidate_skills": ["Python"],
            "job_requirements": {},
        },
        thread="app:t3",
    )
    assert snap.next == ("recruiter_decision",)
    assert snap.values["outcome"] == "reject_recommended"
    assert snap.values["route_label"] == "reject_recommended"
    assert snap.values["score_breakdown"]["final_score"] == 40.0

    graph.invoke(Command(resume={"action": "reject", "notes": "not a fit"}), config)
    done = graph.get_state(config)
    assert done.next == ()
    assert done.values["final_status"] == "rejected"


def test_override_advance_requires_a_reason():
    graph, config, snap = _run(
        WEAK_DRAFTS,
        {
            "redacted_resume": "Python listed, nothing else.",
            "required_skills": ["Python"],
            "preferred_skills": ["Docker"],
            "candidate_skills": ["Python"],
            "job_requirements": {},
        },
        thread="app:t4",
    )
    assert snap.next == ("recruiter_decision",)
    with pytest.raises(ValueError, match="override_reason"):
        graph.invoke(Command(resume={"action": "override_advance", "notes": ""}), config)
    assert graph.get_state(config).next == ("recruiter_decision",)


def test_override_advance_with_reason_advances():
    graph, config, snap = _run(
        WEAK_DRAFTS,
        {
            "redacted_resume": "Python listed, nothing else.",
            "required_skills": ["Python"],
            "preferred_skills": ["Docker"],
            "candidate_skills": ["Python"],
            "job_requirements": {},
        },
        thread="app:t5",
    )
    assert snap.next == ("recruiter_decision",)
    graph.invoke(
        Command(resume={"action": "override_advance", "override_reason": "referral"}),
        config,
    )
    done = graph.get_state(config)
    assert done.next == ("approve_plan",)
    assert done.values["pending_action"] == "approve_plan"


def test_pause_survives_a_new_graph_on_the_same_checkpointer():
    """Process restart: drop the compiled graph, keep the saver, resume."""
    saver = InMemorySaver()
    llm = FakeLLM(DRAFTS)
    config = {"configurable": {"thread_id": "app:restart"}}
    payload = {
        "redacted_resume": "Python and PostgreSQL at Acme.",
        "required_skills": ["Python", "PostgreSQL"],
        "preferred_skills": ["Docker"],
        "candidate_skills": ["Python", "PostgreSQL", "Docker"],
        "job_requirements": {},
    }
    first = build_application_graph(saver, llm=llm)
    first.invoke(payload, config)
    assert first.get_state(config).next == ("recruiter_decision",)
    del first

    restarted = build_application_graph(saver, llm=llm)
    snap = restarted.get_state(config)
    assert snap.next == ("recruiter_decision",)
    assert snap.values["outcome"] == "recruiter_review"
    restarted.invoke(Command(resume={"action": "reject", "notes": "after restart"}), config)
    done = restarted.get_state(config)
    assert done.next == ()
    assert done.values["final_status"] == "rejected"
    assert done.values["recruiter_decision"]["notes"] == "after restart"


@pytest.mark.parametrize(
    ("payload", "drafts", "outcome"),
    [
        (
            {
                "redacted_resume": "Python and PostgreSQL.",
                "required_skills": ["Python", "PostgreSQL"],
                "preferred_skills": ["Docker"],
                "candidate_skills": ["Python", "PostgreSQL", "Docker"],
                "job_requirements": {},
            },
            DRAFTS,
            "recruiter_review",
        ),
        (
            {
                "redacted_resume": "Python only.",
                "required_skills": ["Python", "PostgreSQL"],
                "preferred_skills": [],
                "candidate_skills": ["Python"],
                "job_requirements": {},
            },
            DRAFTS,
            "needs_review",
        ),
        (
            {
                "redacted_resume": "Python listed.",
                "required_skills": ["Python"],
                "preferred_skills": ["Docker"],
                "candidate_skills": ["Python"],
                "job_requirements": {},
            },
            WEAK_DRAFTS,
            "reject_recommended",
        ),
    ],
)
def test_every_routing_branch_still_interrupts(payload, drafts, outcome):
    _, _, snap = _run(drafts, payload, thread=f"app:{outcome}")
    assert snap.next == ("recruiter_decision",)
    assert snap.values["outcome"] == outcome
    assert snap.values["pending_action"] == "recruiter_decision"
