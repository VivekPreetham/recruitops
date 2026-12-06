from app.orchestration.state import merge_dicts
from app.orchestration.subgraphs.evaluation import build_evaluation_subgraph
from app.schemas.evaluation_outputs import (
    EducationAnalysis,
    EvaluationResult,
    ExperienceAnalysis,
    ResumeAnalysis,
    SkillItem,
    SkillsAnalysis,
)
from tests.helpers import FakeLLM

RESUME = ResumeAnalysis(
    completeness="adequate",
    career_progression="strong",
    project_alignment="adequate",
    evidence=[],
)
SKILLS = SkillsAnalysis(items=[SkillItem(skill="Python", status="matched", evidence="Listed")])
EXPERIENCE = ExperienceAnalysis(
    overall="adequate",
    responsibilities="adequate",
    role_relevance="adequate",
    industry_relevance="weak",
    evidence=[],
)
EDUCATION = EducationAnalysis(
    overall="strong",
    degree_fit="strong",
    field_fit="adequate",
    evidence=[],
)
EVALUATION = EvaluationResult(
    strengths=["Python"],
    weaknesses=[],
    risks=[],
    missing_requirements=[],
    recommendation="Match",
    confidence="medium",
)


def _drafts(**overrides):
    drafts = {
        ResumeAnalysis: RESUME,
        SkillsAnalysis: SKILLS,
        ExperienceAnalysis: EXPERIENCE,
        EducationAnalysis: EDUCATION,
        EvaluationResult: EVALUATION,
    }
    drafts.update(overrides)
    return drafts


def test_merge_dicts_keeps_sibling_keys():
    merged = merge_dicts({"resume": {"a": 1}}, {"skills": {"b": 2}})
    assert merged["resume"]["a"] == 1
    assert merged["skills"]["b"] == 2


def test_subgraph_fans_out_then_evaluates():
    llm = FakeLLM(_drafts())
    graph = build_evaluation_subgraph(llm=llm)
    out = graph.invoke(
        {
            "redacted_resume": "Python developer at Acme.",
            "job_requirements": {"required_skills": ["Python"], "preferred_skills": ["Docker"]},
            "candidate_skills": ["Python"],
        }
    )

    assert set(out["analyses"]) == {"resume", "skills", "experience", "education"}
    assert out["analyses"]["resume"]["completeness"] == "adequate"
    assert out["analyses"]["skills"]["items"][0]["status"] == "matched"
    assert out["evaluation"]["recommendation"] == "Match"
    assert "final_score" not in out["evaluation"]
    assert llm.calls == 5
    assert out["required_skills"] == ["Python"]
    assert out["preferred_skills"] == ["Docker"]


def test_subgraph_evaluation_never_includes_a_numeric_score():
    graph = build_evaluation_subgraph(llm=FakeLLM(_drafts()))
    out = graph.invoke({"redacted_resume": "x", "job_requirements": {}})
    assert "final_score" not in out
    assert "score_breakdown" not in out
    assert out["evaluation"]["recommendation"] in {"Strong Match", "Match", "Weak Match", "Needs Review"}
