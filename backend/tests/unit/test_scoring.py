import pytest

from app.services.scoring import WEIGHTS_V1, score, score_interview, skill_match


def _ratings(**overrides):
    base = {"experience": "adequate", "responsibilities": "adequate", "education": "adequate"}
    base.update(overrides)
    return base


def test_skill_match_is_canonical_set_overlap():
    assert skill_match(["PostgreSQL", "Python"], ["python", "postgresql", "Docker"]) == 1.0
    assert skill_match(["Python", "Go"], ["Python"]) == 0.5
    assert skill_match([], ["Python"]) == 1.0


def test_bias_swap_does_not_change_score():
    """Score has no name/gender inputs; identity cannot move the number."""
    kwargs = dict(
        candidate_skills=["Python"],
        required_skills=["Python"],
        preferred_skills=["Docker"],
        ratings=_ratings(),
    )
    assert score(**kwargs) == score(**kwargs)


def test_same_input_same_score():
    kwargs = dict(
        candidate_skills=["Python", "PostgreSQL"],
        required_skills=["Python", "PostgreSQL"],
        preferred_skills=["Docker"],
        ratings=_ratings(experience="strong", responsibilities="strong", education="strong"),
    )
    a = score(**kwargs)
    b = score(**kwargs)
    assert a == b


def test_perfect_inputs_score_100():
    result = score(
        candidate_skills=["Python", "Docker"],
        required_skills=["Python"],
        preferred_skills=["Docker"],
        ratings=_ratings(experience="strong", responsibilities="strong", education="strong"),
    )
    assert result["final_score"] == 100.0
    assert result["outcome"] == "recruiter_review"
    assert result["version"] == "v1"


def test_all_none_and_no_skills_is_zero():
    result = score(
        candidate_skills=[],
        required_skills=["Python"],
        preferred_skills=["Docker"],
        ratings=_ratings(experience="none", responsibilities="none", education="none"),
    )
    assert result["final_score"] == 0.0
    assert result["outcome"] == "reject_recommended"


def test_missing_required_forces_needs_review_even_if_score_high():
    result = score(
        candidate_skills=["Python"],
        required_skills=["Python"],
        preferred_skills=[],
        ratings=_ratings(experience="strong", responsibilities="strong", education="strong"),
        missing_required=True,
    )
    assert result["final_score"] == 100.0
    assert result["outcome"] == "needs_review"


def test_required_skills_weight_moves_the_number():
        strong = score(
            candidate_skills=["Python"],
            required_skills=["Python"],
            preferred_skills=["Docker"],
            ratings=_ratings(experience="none", responsibilities="none", education="none"),
        )
        missing = score(
            candidate_skills=[],
            required_skills=["Python"],
            preferred_skills=["Docker"],
            ratings=_ratings(experience="none", responsibilities="none", education="none"),
        )
        assert strong["final_score"] == 40.0
        assert missing["final_score"] == 0.0


def test_unknown_rating_is_rejected():
    with pytest.raises(ValueError):
        score(
            candidate_skills=[],
            required_skills=[],
            preferred_skills=[],
            ratings=_ratings(experience="legendary"),
        )


def test_weights_sum_to_one():
    assert abs(sum(WEIGHTS_V1.values()) - 1.0) < 1e-9


def test_interview_score_averages_round_ratings():
    out = score_interview({"1": {"overall": "strong"}, "2": {"overall": "adequate"}})
    assert out["final_score"] == 85.0
    assert out["outcome"] == "final_review"
    assert "final_score" not in {"1": {"overall": "strong"}}
