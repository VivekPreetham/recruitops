from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.orchestration.state import ApplicationState
from app.orchestration.subgraphs.evaluation import build_evaluation_subgraph
from app.services.scoring import score_from_analyses

ALLOWED_ACTIONS = ("advance", "reject", "override_advance", "request_review")


def build_application_graph(checkpointer, llm: BaseChatModel | None = None):
    evaluation_subgraph = build_evaluation_subgraph(llm=llm)

    def apply_business_rules(state: ApplicationState) -> dict:
        if "final_score" in (state.get("evaluation") or {}):
            raise ValueError("LLM evaluation included a numeric score")
        breakdown = score_from_analyses(
            analyses=state["analyses"],
            candidate_skills=list(state.get("candidate_skills") or []),
            required_skills=list(state.get("required_skills") or []),
            preferred_skills=list(state.get("preferred_skills") or []),
        )
        return {"score_breakdown": breakdown, "outcome": breakdown["outcome"]}

    def needs_review_flag(state: ApplicationState) -> dict:
        return {"route_label": "needs_review", "pending_action": "recruiter_decision"}

    def recruiter_review_prep(state: ApplicationState) -> dict:
        return {"route_label": "recruiter_review", "pending_action": "recruiter_decision"}

    def reject_recommendation(state: ApplicationState) -> dict:
        return {"route_label": "reject_recommended", "pending_action": "recruiter_decision"}

    def recruiter_decision_node(state: ApplicationState) -> dict:
        decision = interrupt(
            {
                "type": "recruiter_review",
                "ai_recommendation": (state.get("evaluation") or {}).get("recommendation"),
                "score": (state.get("score_breakdown") or {}).get("final_score"),
                "outcome": state.get("outcome"),
                "allowed_actions": list(ALLOWED_ACTIONS),
            }
        )
        action = decision.get("action")
        if action not in ALLOWED_ACTIONS:
            raise ValueError(f"Invalid recruiter action: {action}")
        if action == "override_advance" and not str(decision.get("override_reason") or "").strip():
            raise ValueError("override_advance requires override_reason")
        return {"recruiter_decision": decision}

    def finalize_rejected(state: ApplicationState) -> dict:
        return {"final_status": "rejected", "pending_action": None}

    def finalize_advanced(state: ApplicationState) -> dict:
        return {"final_status": "advanced", "pending_action": None}

    def route_by_outcome(state: ApplicationState) -> str:
        return state["outcome"]

    def route_by_decision(state: ApplicationState) -> str:
        action = (state.get("recruiter_decision") or {}).get("action")
        if action == "reject":
            return "reject"
        return "advance"

    builder = StateGraph(ApplicationState)
    builder.add_node("candidate_evaluation", evaluation_subgraph)
    builder.add_node("apply_business_rules", apply_business_rules)
    builder.add_node("needs_review_flag", needs_review_flag)
    builder.add_node("recruiter_review_prep", recruiter_review_prep)
    builder.add_node("reject_recommendation", reject_recommendation)
    builder.add_node("recruiter_decision", recruiter_decision_node)
    builder.add_node("finalize_rejected", finalize_rejected)
    builder.add_node("finalize_advanced", finalize_advanced)

    builder.add_edge(START, "candidate_evaluation")
    builder.add_edge("candidate_evaluation", "apply_business_rules")
    builder.add_conditional_edges(
        "apply_business_rules",
        route_by_outcome,
        {
            "needs_review": "needs_review_flag",
            "recruiter_review": "recruiter_review_prep",
            "reject_recommended": "reject_recommendation",
        },
    )
    builder.add_edge("needs_review_flag", "recruiter_decision")
    builder.add_edge("recruiter_review_prep", "recruiter_decision")
    builder.add_edge("reject_recommendation", "recruiter_decision")
    builder.add_conditional_edges(
        "recruiter_decision",
        route_by_decision,
        {"reject": "finalize_rejected", "advance": "finalize_advanced"},
    )
    builder.add_edge("finalize_rejected", END)
    builder.add_edge("finalize_advanced", END)
    return builder.compile(checkpointer=checkpointer)
