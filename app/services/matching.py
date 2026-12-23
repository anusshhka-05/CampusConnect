"""Deterministic skill-matching and stipend helpers for internships.

No external AI services or paid APIs are used. Every score is computed
transparently from set overlap between a student's profile skills and an
internship's comma-separated `required_skills`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Iterable

from app.models import Internship

# Small, readable alias map so common variants match fairly
_SKILL_ALIASES = {
    "js": "javascript",
    "py": "python",
    "html5": "html/css",
    "css3": "html/css",
    "html": "html/css",
    "css": "html/css",
    "reactjs": "react",
    "nodejs": "node.js",
    "ml": "machine learning",
    "postgres": "sql",
    "postgresql": "sql",
    "mysql": "sql",
    "sqlite": "sql",
    "ui/ux": "ui/ux design",
}


def normalize_skill(name: str) -> str:
    """Lowercase, trim, collapse spaces, and map common skill aliases."""
    cleaned = " ".join((name or "").strip().lower().split())
    return _SKILL_ALIASES.get(cleaned, cleaned)


def parse_stipend_amount(stipend_text: str | None) -> int | None:
    """Extract a numeric monthly stipend value (e.g. '₹12,000 / month' -> 12000).

    Returns 0 for explicit unpaid/volunteer listings, and None when no figure
    is available.
    """
    if not stipend_text:
        return None
    lowered = stipend_text.lower()
    if "unpaid" in lowered or "volunteer" in lowered:
        return 0
    # Grab the first number group (supports comma-separated thousands)
    match = re.search(r"(\d[\d,]*)", stipend_text)
    if not match:
        return None
    try:
        return int(match.group(1).replace(",", ""))
    except ValueError:
        return None


@dataclass(frozen=True)
class SkillMatchResult:
    """Explainable skill match breakdown for one student and one internship."""

    score: int | None
    matched_skills: list[str]
    missing_skills: list[str]
    has_student_skills: bool
    label: str
    badge_class: str


def compute_skill_match(
    student_skill_names: Iterable[str],
    internship: Internship,
) -> SkillMatchResult:
    """Compute a deterministic percentage match between student & listing.

    Formula:
        score = round((len(matched_required_skills) / len(required_skills)) * 100)
    """
    student_normalized = {normalize_skill(s) for s in student_skill_names if s and s.strip()}
    required = internship.skills_list()

    if not required:
        return SkillMatchResult(
            score=None,
            matched_skills=[],
            missing_skills=[],
            has_student_skills=bool(student_normalized),
            label="Open to all skills",
            badge_class="text-bg-info-subtle text-info-emphasis border",
        )

    if not student_normalized:
        return SkillMatchResult(
            score=0,
            matched_skills=[],
            missing_skills=required,
            has_student_skills=False,
            label="Add skills to match",
            badge_class="text-bg-secondary-subtle border",
        )

    matched: list[str] = []
    missing: list[str] = []
    for skill in required:
        if normalize_skill(skill) in student_normalized:
            matched.append(skill)
        else:
            missing.append(skill)

    score = round((len(matched) / len(required)) * 100)

    if score >= 75:
        label = "Strong Match"
        badge_class = "text-bg-success-subtle text-success border"
    elif score >= 50:
        label = "Good Match"
        badge_class = "text-bg-primary-subtle text-primary border"
    elif score > 0:
        label = "Partial Match"
        badge_class = "text-bg-warning-subtle text-warning-emphasis border"
    else:
        label = "Skill Gap"
        badge_class = "text-bg-secondary-subtle border"

    return SkillMatchResult(
        score=score,
        matched_skills=matched,
        missing_skills=missing,
        has_student_skills=True,
        label=label,
        badge_class=badge_class,
    )


def get_recommended_internships(
    student_skill_names: Iterable[str],
    internships: Iterable[Internship],
    exclude_ids: set[int] | None = None,
    limit: int = 3,
) -> list[tuple[Internship, SkillMatchResult]]:
    """Return top open, non-expired internships ranked deterministically.

    Sort priority:
      1. Highest skill match score first
      2. Nearest upcoming deadline first
      3. Alphabetical title (tie-breaker for full determinism)
    """
    excluded = exclude_ids or set()
    skill_list = list(student_skill_names)
    ranked: list[tuple[Internship, SkillMatchResult]] = []

    for item in internships:
        if not item.is_active or item.is_expired or item.id in excluded:
            continue
        match = compute_skill_match(skill_list, item)
        ranked.append((item, match))

    def sort_key(pair: tuple[Internship, SkillMatchResult]):
        item, match = pair
        score_val = match.score if match.score is not None else -1
        deadline_val = item.deadline or date.max
        return (-score_val, deadline_val, item.title.lower())

    ranked.sort(key=sort_key)
    return ranked[:limit]
