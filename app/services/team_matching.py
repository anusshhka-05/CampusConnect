"""Deterministic matching between student profile skills and teams."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from app.models import Team
from app.services.matching import normalize_skill


@dataclass(frozen=True)
class TeamMatchResult:
    """Explainable skill overlap for a student and team."""

    score: int | None
    matched_skills: list[str]
    missing_skills: list[str]
    has_student_skills: bool
    label: str


def compute_team_skill_match(
    student_skill_names: Iterable[str], team: Team
) -> TeamMatchResult:
    """Return a percentage based on required skills matched by the student."""
    student_skills = {
        normalize_skill(skill)
        for skill in student_skill_names
        if skill and skill.strip()
    }
    required_skills = team.skills_list()
    if not required_skills:
        return TeamMatchResult(
            score=None,
            matched_skills=[],
            missing_skills=[],
            has_student_skills=bool(student_skills),
            label="Open to all skills",
        )
    if not student_skills:
        return TeamMatchResult(
            score=0,
            matched_skills=[],
            missing_skills=required_skills,
            has_student_skills=False,
            label="Add profile skills",
        )

    matched = [
        skill for skill in required_skills if normalize_skill(skill) in student_skills
    ]
    missing = [skill for skill in required_skills if skill not in matched]
    score = round(len(matched) / len(required_skills) * 100)
    if score >= 75:
        label = "Strong Match"
    elif score >= 50:
        label = "Good Match"
    elif score:
        label = "Partial Match"
    else:
        label = "Skill Gap"
    return TeamMatchResult(
        score=score,
        matched_skills=matched,
        missing_skills=missing,
        has_student_skills=True,
        label=label,
    )
