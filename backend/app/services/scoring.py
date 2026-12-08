from typing import Literal

Rating = Literal["strong", "adequate", "weak", "none"]
Outcome = Literal["recruiter_review", "needs_review", "reject_recommended"]

SCORING_VERSION = "v1"

WEIGHTS_V1 = {
    "required_skills": 0.40,
    "experience": 0.25,
    "responsibilities": 0.15,
    "preferred_skills": 0.10,
    "education": 0.10,
}

RATING_VALUE = {"strong": 1.0, "adequate": 0.7, "weak": 0.3, "none": 0.0}

THRESHOLDS_V1 = {"advance": 70.0, "reject": 40.0}

RATING_DIMENSIONS = ("experience", "responsibilities", "education")


def _norm(names: list[str]) -> set[str]:
    return {n.strip().lower() for n in names if n and n.strip()}


def skill_match(required: list[str], candidate: list[str]) -> float:
    """Fraction of required/preferred skills the candidate has. Names must already be canonical."""
    need = _norm(required)
    if not need:
        return 1.0
    have = _norm(candidate)
    return len(need & have) / len(need)


def _rating_value(rating: str) -> float:
    key = rating.strip().lower()
    if key not in RATING_VALUE:
        raise ValueError(f"Unknown rating: {rating}")
    return RATING_VALUE[key]


def score(
    *,
    candidate_skills: list[str],
    required_skills: list[str],
    preferred_skills: list[str],
    ratings: dict[str, str],
    missing_required: bool = False,
    weights: dict[str, float] | None = None,
    thresholds: dict[str, float] | None = None,
    version: str = SCORING_VERSION,
) -> dict:
    """Turn catalog matches + categorical ratings into a 0–100 score. No LLM."""
    w = weights or WEIGHTS_V1
    t = thresholds or THRESHOLDS_V1
    required_match = skill_match(required_skills, candidate_skills)
    preferred_match = skill_match(preferred_skills, candidate_skills)
    dims_0_1 = {
        "required_skills": required_match,
        "preferred_skills": preferred_match,
        "experience": _rating_value(ratings["experience"]),
        "responsibilities": _rating_value(ratings["responsibilities"]),
        "education": _rating_value(ratings["education"]),
    }
    weighted = sum(w[name] * dims_0_1[name] for name in w)
    final = round(100.0 * weighted, 2)
    dimensions = {name: round(100.0 * value, 2) for name, value in dims_0_1.items()}
    if missing_required:
        outcome: Outcome = "needs_review"
    elif final >= t["advance"]:
        outcome = "recruiter_review"
    elif final <= t["reject"]:
        outcome = "reject_recommended"
    else:
        outcome = "recruiter_review"

    return {
        "version": version,
        "final_score": final,
        "outcome": outcome,
        "dimensions": dimensions,
        "weights": w,
        "thresholds": t,
        "required_skill_match": round(required_match, 4),
        "preferred_skill_match": round(preferred_match, 4),
    }


INTERVIEW_THRESHOLDS = {"advance": 70.0, "reject": 40.0}


def score_interview(round_evals: dict, version: str = SCORING_VERSION) -> dict:
    """Average round ratings into 0-100. LLM output is not a number."""
    if not round_evals:
        raise ValueError("No interview round evaluations")
    values = []
    rounds = {}
    for key, row in round_evals.items():
        overall = _rating_value(row["overall"])
        values.append(overall)
        rounds[str(key)] = round(100.0 * overall, 2)
    final = round(100.0 * (sum(values) / len(values)), 2)
    t = INTERVIEW_THRESHOLDS
    if final >= t["advance"]:
        outcome = "final_review"
    elif final <= t["reject"]:
        outcome = "reject_recommended"
    else:
        outcome = "final_review"
    return {
        "version": version,
        "final_score": final,
        "outcome": outcome,
        "rounds": rounds,
        "thresholds": t,
    }


def score_from_analyses(
    *,
    analyses: dict,
    candidate_skills: list[str],
    required_skills: list[str],
    preferred_skills: list[str],
) -> dict:
    """Map specialist ratings + catalog skills to a score. LLM output is not a number."""
    experience = analyses["experience"]
    education = analyses["education"]
    required_match = skill_match(required_skills, candidate_skills)
    return score(
        candidate_skills=candidate_skills,
        required_skills=required_skills,
        preferred_skills=preferred_skills,
        ratings={
            "experience": experience["overall"],
            "responsibilities": experience["responsibilities"],
            "education": education["overall"],
        },
        missing_required=required_match < 1.0,
    )
