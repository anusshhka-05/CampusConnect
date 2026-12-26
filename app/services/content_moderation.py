"""Shared report-target validation and reversible visibility controls."""

from __future__ import annotations

from app.extensions import db
from app.models import ContentReport, Event, Internship, Resource, Team
from app.models.content_report import CONTENT_REPORT_TARGETS

CONTENT_MODELS = {
    "team": Team,
    "resource": Resource,
    "internship": Internship,
    "event": Event,
}


def get_report_target(target_type: str, target_id: int):
    """Load a supported report target without trusting client-supplied types."""
    model = CONTENT_MODELS.get(target_type)
    if model is None:
        return None
    return db.session.get(model, target_id)


def is_public_report_target(target_type: str, target) -> bool:
    """Check that a report target is currently available to students."""
    if target is None or target_type not in CONTENT_REPORT_TARGETS:
        return False
    if target.is_moderated_hidden:
        return False
    if target_type == "resource":
        return target.review_status == "Approved" and target.is_approved
    if target_type == "internship":
        return target.is_active
    if target_type == "event":
        return target.is_published
    return target_type == "team"


def get_report_target_title(report: ContentReport) -> str:
    """Return a safe admin-facing label, including for removed target records."""
    target = get_report_target(report.target_type, report.target_id)
    if target is None:
        return "Content no longer available"
    if report.target_type == "team":
        return target.name
    return target.title


def target_owner_id(target_type: str, target) -> int | None:
    if target_type == "team":
        return target.owner_id
    if target_type == "resource":
        return target.uploader_id
    if target_type == "internship":
        return target.created_by_id
    if target_type == "event":
        return target.created_by_id
    return None
