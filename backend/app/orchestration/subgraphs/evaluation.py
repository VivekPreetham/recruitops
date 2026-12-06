from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import END, START, StateGraph

from app.agents.evaluation_agents import (
    analyze_education,
    analyze_evaluation,
    analyze_experience,
    analyze_resume,
    analyze_skills,
)
from app.orchestration.retry import LLM_RETRY
from app.orchestration.state import EvaluationState


def build_evaluation_subgraph(llm: BaseChatModel | None = None):
    def prepare_context(state: EvaluationState) -> dict:
        reqs = state.get("job_requirements") or {}
        return {
            "required_skills": list(state.get("required_skills") or reqs.get("required_skills") or []),
            "preferred_skills": list(
                state.get("preferred_skills") or reqs.get("preferred_skills") or []
            ),
            "candidate_skills": list(state.get("candidate_skills") or []),
            "redacted_resume": state.get("redacted_resume") or "",
            "job_requirements": reqs,
        }

    def resume_node(state: EvaluationState) -> dict:
        out = analyze_resume(state["redacted_resume"], state["job_requirements"], llm=llm)
        return {"analyses": {"resume": out.model_dump()}}

    def skills_node(state: EvaluationState) -> dict:
        out = analyze_skills(
            state["required_skills"],
            state["preferred_skills"],
            state["candidate_skills"],
            state["redacted_resume"],
            llm=llm,
        )
        return {"analyses": {"skills": out.model_dump()}}

    def experience_node(state: EvaluationState) -> dict:
        out = analyze_experience(state["redacted_resume"], state["job_requirements"], llm=llm)
        return {"analyses": {"experience": out.model_dump()}}

    def education_node(state: EvaluationState) -> dict:
        out = analyze_education(state["redacted_resume"], state["job_requirements"], llm=llm)
        return {"analyses": {"education": out.model_dump()}}

    def evaluation_node(state: EvaluationState) -> dict:
        analyses = state["analyses"]
        out = analyze_evaluation(
            analyses["resume"],
            analyses["skills"],
            analyses["experience"],
            analyses["education"],
            llm=llm,
        )
        return {"evaluation": out.model_dump()}

    builder = StateGraph(EvaluationState)
    builder.add_node("prepare_context", prepare_context)
    builder.add_node("resume", resume_node, retry_policy=LLM_RETRY)
    builder.add_node("skills", skills_node, retry_policy=LLM_RETRY)
    builder.add_node("experience", experience_node, retry_policy=LLM_RETRY)
    builder.add_node("education", education_node, retry_policy=LLM_RETRY)
    builder.add_node("evaluation", evaluation_node, retry_policy=LLM_RETRY)
    builder.add_edge(START, "prepare_context")
    for specialist in ("resume", "skills", "experience", "education"):
        builder.add_edge("prepare_context", specialist)
        builder.add_edge(specialist, "evaluation")
    builder.add_edge("evaluation", END)
    return builder.compile()
