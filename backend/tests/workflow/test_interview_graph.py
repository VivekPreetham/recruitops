from langgraph.types import Command

from tests.workflow.test_application_graph import DRAFTS, _run


def _answers_from_state(values: dict) -> dict:
    out = {}
    for round_key, bundle in (values.get("questions") or {}).items():
        for idx, _item in enumerate((bundle or {}).get("questions") or []):
            out[f"{round_key}:{idx}"] = "I shipped Python services with tests and Postgres."
    return out


def test_advance_enters_interview_and_hire_completes():
    graph, config, snap = _run(
        DRAFTS,
        {
            "redacted_resume": "Python and PostgreSQL at Acme.",
            "required_skills": ["Python", "PostgreSQL"],
            "preferred_skills": ["Docker"],
            "candidate_skills": ["Python", "PostgreSQL", "Docker"],
            "job_requirements": {},
        },
        thread="app:interview",
    )
    assert snap.next == ("recruiter_decision",)
    graph.invoke(Command(resume={"action": "advance", "notes": "ok"}), config)
    plan = graph.get_state(config)
    assert plan.next == ("approve_plan",)
    assert plan.values["pending_action"] == "approve_plan"
    assert plan.values["plan"]["rounds"]

    graph.invoke(Command(resume={"approved": True}), config)
    waiting = graph.get_state(config)
    assert waiting.next == ("await_answers",)
    assert waiting.values["pending_action"] == "await_answers"
    assert waiting.values["questions"]

    graph.invoke(Command(resume={"answers": _answers_from_state(waiting.values)}), config)
    review = graph.get_state(config)
    assert review.next == ("interviewer_review",)
    assert review.values["pending_action"] == "interviewer_review"
    assert "final_score" not in (review.values.get("round_evals") or {}).get("1", {})
    assert review.values["interview_score"]["final_score"] == 100.0
    assert review.values["interview_outcome"] == "final_review"

    graph.invoke(Command(resume={"action": "confirm"}), config)
    final = graph.get_state(config)
    assert final.next == ("final_decision",)
    assert final.values["pending_action"] == "final_decision"

    graph.invoke(Command(resume={"action": "hire"}), config)
    done = graph.get_state(config)
    assert done.next == ()
    assert done.values["final_status"] == "hired"


def test_interviewer_reject_still_pauses_for_final_human():
    graph, config, _ = _run(
        DRAFTS,
        {
            "redacted_resume": "Python and PostgreSQL at Acme.",
            "required_skills": ["Python", "PostgreSQL"],
            "preferred_skills": ["Docker"],
            "candidate_skills": ["Python", "PostgreSQL", "Docker"],
            "job_requirements": {},
        },
        thread="app:interview-reject",
    )
    graph.invoke(Command(resume={"action": "advance"}), config)
    graph.invoke(Command(resume={"approved": True}), config)
    waiting = graph.get_state(config)
    graph.invoke(Command(resume={"answers": _answers_from_state(waiting.values)}), config)
    graph.invoke(Command(resume={"action": "reject", "notes": "shallow"}), config)
    final = graph.get_state(config)
    assert final.next == ("final_decision",)
    assert final.values["interview_outcome"] == "reject_recommended"
    graph.invoke(Command(resume={"action": "reject"}), config)
    done = graph.get_state(config)
    assert done.values["final_status"] == "rejected"
