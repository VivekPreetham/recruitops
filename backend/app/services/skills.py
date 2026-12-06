import re
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    CandidateSkill,
    JobRequirementSkill,
    JobRequirementsRecord,
    RequirementSkillLevel,
    Skill,
    SkillAlias,
    SkillSource,
)

# (canonical_name, category, aliases) — aliases stored lowercase
CATALOG: list[tuple[str, str, tuple[str, ...]]] = [
    ("Python", "language", ("python3", "py")),
    ("JavaScript", "language", ("js", "ecmascript")),
    ("TypeScript", "language", ("ts",)),
    ("Java", "language", ()),
    ("Go", "language", ("golang",)),
    ("PostgreSQL", "database", ("postgres", "postgresql", "psql")),
    ("Redis", "database", ()),
    ("Docker", "infra", ()),
    ("Kubernetes", "infra", ("k8s",)),
    ("AWS", "cloud", ("amazon web services",)),
    ("Git", "tooling", ()),
    ("FastAPI", "framework", ()),
    ("Django", "framework", ()),
    ("React", "framework", ("react.js", "reactjs")),
    ("Node.js", "runtime", ("nodejs", "node.js", "node")),
    ("LangChain", "ai", ()),
    ("LangGraph", "ai", ()),
]


def ensure_catalog(db: Session) -> None:
    existing = {
        name.lower(): skill_id
        for name, skill_id in db.execute(select(Skill.canonical_name, Skill.id))
    }
    alias_rows = set(db.scalars(select(SkillAlias.alias)))
    for canonical, category, aliases in CATALOG:
        skill_id = existing.get(canonical.lower())
        if skill_id is None:
            skill = Skill(canonical_name=canonical, category=category)
            db.add(skill)
            db.flush()
            skill_id = skill.id
            existing[canonical.lower()] = skill_id
        for alias in (canonical, *aliases):
            key = alias.lower()
            if key in alias_rows:
                continue
            db.add(SkillAlias(alias=key, skill_id=skill_id))
            alias_rows.add(key)
    db.flush()


def get_or_create(db: Session, raw: str) -> Skill | None:
    name = raw.strip()
    if not name:
        return None
    key = name.lower()
    alias = db.scalar(select(SkillAlias).where(SkillAlias.alias == key))
    if alias is not None:
        return db.get(Skill, alias.skill_id)
    skill = db.scalar(select(Skill).where(func.lower(Skill.canonical_name) == key))
    if skill is not None:
        return skill
    skill = Skill(canonical_name=name, category=None)
    db.add(skill)
    db.flush()
    db.add(SkillAlias(alias=key, skill_id=skill.id))
    return skill


def _boundary_re(term: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", re.IGNORECASE)


def find_in_text(db: Session, text: str) -> list[Skill]:
    ensure_catalog(db)
    rows = db.execute(
        select(SkillAlias.alias, Skill).join(Skill, Skill.id == SkillAlias.skill_id)
    ).all()
    rows = sorted(rows, key=lambda r: len(r[0]), reverse=True)
    found: dict[uuid.UUID, Skill] = {}
    for alias, skill in rows:
        if skill.id in found:
            continue
        if _boundary_re(alias).search(text):
            found[skill.id] = skill
    return list(found.values())


def attach_to_profile(db: Session, profile_id, organization_id, text: str) -> list[str]:
    skills = find_in_text(db, text)
    names = []
    for skill in sorted(skills, key=lambda s: s.canonical_name.lower()):
        db.add(
            CandidateSkill(
                organization_id=organization_id,
                profile_id=profile_id,
                skill_id=skill.id,
                years=None,
                source=SkillSource.resume,
            )
        )
        names.append(skill.canonical_name)
    return names


def link_job_requirements(db: Session, record: JobRequirementsRecord, data: dict) -> None:
    ensure_catalog(db)
    seen: set[uuid.UUID] = set()
    for raw in data.get("required_skills") or []:
        skill = get_or_create(db, raw)
        if skill is None or skill.id in seen:
            continue
        seen.add(skill.id)
        db.add(
            JobRequirementSkill(
                organization_id=record.organization_id,
                job_requirements_id=record.id,
                skill_id=skill.id,
                level=RequirementSkillLevel.required,
            )
        )
    for raw in data.get("preferred_skills") or []:
        skill = get_or_create(db, raw)
        if skill is None or skill.id in seen:
            continue
        seen.add(skill.id)
        db.add(
            JobRequirementSkill(
                organization_id=record.organization_id,
                job_requirements_id=record.id,
                skill_id=skill.id,
                level=RequirementSkillLevel.preferred,
            )
        )


def canonical_names_for_profile(db: Session, profile_id) -> list[str]:
    return list(
        db.scalars(
            select(Skill.canonical_name)
            .join(CandidateSkill, CandidateSkill.skill_id == Skill.id)
            .where(CandidateSkill.profile_id == profile_id)
            .order_by(Skill.canonical_name)
        )
    )


def skill_names_for_requirements(
    db: Session, job_requirements_id, level: RequirementSkillLevel
) -> list[str]:
    return list(
        db.scalars(
            select(Skill.canonical_name)
            .join(JobRequirementSkill, JobRequirementSkill.skill_id == Skill.id)
            .where(
                JobRequirementSkill.job_requirements_id == job_requirements_id,
                JobRequirementSkill.level == level,
            )
            .order_by(Skill.canonical_name)
        )
    )
