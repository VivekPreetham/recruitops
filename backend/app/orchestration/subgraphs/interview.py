from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send, interrupt

from app.agents.interview_agents import (
    evaluate_round_answers,
    generate_round_questions,
    plan_interview as plan_interview_agent,
)
from app.orchestration.retry import LLM_RETRY
from app.orchestration.state import ApplicationState
from app.services.scoring import score_interview

INTERVIEWER_ACTIONS = ("confirm", "reject", "override_advance")


def attach_interview(builder, llm: BaseChatModel | None = None) -> None:
    """Add interview nodes onto the main application graph (same checkpointer)."""

    def plan_node(state: ApplicationState) -> dict:
        plan = plan_interview_agent(
            state.get("redacted_resume") or "",
            state.get("job_requirements") or {},
            state.get("evaluation") or {},
            list(state.get("candidate_skills") or []),
            llm=llm,
        )
        return {"plan": plan.model_dump(), "pending_action": "approve_plan"}

    def approve_plan_node(state: ApplicationState) -> dict:
        payload = interrupt(
            {
                "type": "approve_plan",
                "plan": state.get("plan") or {},
                "allowed_actions": ["approve"],
            }
        )
        plan = payload.get("plan") or state.get("plan") or {}
        return {"plan": plan, "pending_action": "generate_questions"}

    def fanout_questions(state: ApplicationState):
        rounds = (state.get("plan") or {}).get("rounds") or []
        return [
            Send(
                "generate_round",
                {
                    "round_no": r["round_no"],
                    "focus": r.get("focus") or "general",
                    "question_count": int(r.get("question_count") or 2),
                    "redacted_resume": state.get("redacted_resume") or "",
                    "job_requirements": state.get("job_requirements") or {},
                },
            )
            for r in rounds
        ]

    def generate_round(payload: dict) -> dict:
        round_no = int(payload["round_no"])
        out = generate_round_questions(
            round_no,
            payload.get("focus") or "general",
            int(payload.get("question_count") or 2),
            payload.get("redacted_resume") or "",
            payload.get("job_requirements") or {},
            llm=llm,
        )
        return {"questions": {str(round_no): out.model_dump()}}

    def mark_await_answers(state: ApplicationState) -> dict:
        return {"pending_action": "await_answers"}

    def await_answers_node(state: ApplicationState) -> dict:
        payload = interrupt(
            {
                "type": "await_answers",
                "questions": state.get("questions") or {},
                "allowed_actions": ["submit_answers"],
            }
        )
        return {"answers": payload.get("answers") or {}, "pending_action": "evaluate_answers"}

    def fanout_evals(state: ApplicationState):
        answers = state.get("answers") or {}
        return [
            Send(
                "evaluate_round",
                {
                    "round_no": int(key),
                    "round_questions": value,
                    "answers": answers,
                },
            )
            for key, value in (state.get("questions") or {}).items()
        ]

    def evaluate_round(payload: dict) -> dict:
        round_no = int(payload["round_no"])
        out = evaluate_round_answers(
            round_no,
            payload.get("round_questions") or {},
            payload.get("answers") or {},
            llm=llm,
        )
        return {"round_evals": {str(round_no): out.model_dump()}}

    def aggregate_node(state: ApplicationState) -> dict:
        if any("final_score" in (row or {}) for row in (state.get("round_evals") or {}).values()):
            raise ValueError("LLM interview evaluation included a numeric score")
        breakdown = score_interview(state.get("round_evals") or {})
        return {
            "interview_score": breakdown,
            "interview_outcome": breakdown["outcome"],
            "pending_action": "interviewer_review",
        }

    def interviewer_review_node(state: ApplicationState) -> dict:
        decision = interrupt(
            {
                "type": "interviewer_review",
                "interview_score": (state.get("interview_score") or {}).get("final_score"),
                "interview_outcome": state.get("interview_outcome"),
                "allowed_actions": list(INTERVIEWER_ACTIONS),
            }
        )
        action = decision.get("action")
        if action not in INTERVIEWER_ACTIONS:
            raise ValueError(f"Invalid interviewer action: {action}")
        if action == "override_advance" and not str(decision.get("override_reason") or "").strip():
            raise ValueError("override_advance requires override_reason")
        outcome = state.get("interview_outcome") or "final_review"
        if action == "reject":
            outcome = "reject_recommended"
        elif action == "override_advance":
            outcome = "final_review"
        return {
            "interviewer_decision": decision,
            "interview_outcome": outcome,
            "pending_action": "final_decision",
        }

    builder.add_node("plan_interview", plan_node, retry_policy=LLM_RETRY)
    builder.add_node("approve_plan", approve_plan_node)
    builder.add_node("generate_round", generate_round, retry_policy=LLM_RETRY)
    builder.add_node("mark_await_answers", mark_await_answers)
    builder.add_node("await_answers", await_answers_node)
    builder.add_node("evaluate_round", evaluate_round, retry_policy=LLM_RETRY)
    builder.add_node("aggregate_interview", aggregate_node)
    builder.add_node("interviewer_review", interviewer_review_node)
    builder.add_edge("plan_interview", "approve_plan")
    builder.add_conditional_edges("approve_plan", fanout_questions, ["generate_round"])
    builder.add_edge("generate_round", "mark_await_answers")
    builder.add_edge("mark_await_answers", "await_answers")
    builder.add_conditional_edges("await_answers", fanout_evals, ["evaluate_round"])
    builder.add_edge("evaluate_round", "aggregate_interview")
    builder.add_edge("aggregate_interview", "interviewer_review")


def build_interview_subgraph(llm: BaseChatModel | None = None):
    builder = StateGraph(ApplicationState)
    attach_interview(builder, llm=llm)
    builder.add_edge(START, "plan_interview")
    builder.add_edge("interviewer_review", END)
    return builder.compile()
