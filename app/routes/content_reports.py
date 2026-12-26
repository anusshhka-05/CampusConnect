"""Student report submissions for public CampusConnect content."""

from __future__ import annotations

from flask import Blueprint, abort, current_app, flash, redirect, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from app.extensions import db, limiter
from app.forms.content_report import ContentReportForm
from app.models import ContentReport
from app.services.content_moderation import (
    get_report_target,
    is_public_report_target,
    target_owner_id,
)

content_reports_bp = Blueprint(
    "content_reports",
    __name__,
    url_prefix="/reports",
)


def _target_url(target_type: str, target_id: int) -> str:
    endpoints = {
        "team": ("teams.detail", "team_id"),
        "resource": ("resources.index", None),
        "internship": ("internships.detail", "internship_id"),
        "event": ("events.detail", "event_id"),
    }
    endpoint, parameter = endpoints[target_type]
    return url_for(endpoint, **({parameter: target_id} if parameter else {}))


@content_reports_bp.route("/<target_type>/<int:target_id>", methods=["POST"])
@login_required
@limiter.limit(
    lambda: current_app.config["RATE_LIMIT_REPORT"],
    methods=["POST"],
)
def submit(target_type: str, target_id: int):
    """Create one validated report about visible public content."""
    if current_user.is_admin:
        abort(403)

    target = get_report_target(target_type, target_id)
    if not is_public_report_target(target_type, target):
        abort(404)
    if target_owner_id(target_type, target) == current_user.id:
        abort(403)

    form = ContentReportForm()
    if not form.validate_on_submit():
        flash("Choose a report reason and correct any invalid details.", "warning")
        return redirect(_target_url(target_type, target_id))

    existing = db.session.scalar(
        db.select(ContentReport).filter_by(
            reporter_id=current_user.id,
            target_type=target_type,
            target_id=target_id,
        )
    )
    if existing is not None:
        flash("You have already reported this item.", "info")
        return redirect(_target_url(target_type, target_id))

    db.session.add(
        ContentReport(
            reporter_id=current_user.id,
            target_type=target_type,
            target_id=target_id,
            reason=form.reason.data,
            details=(form.details.data or "").strip() or None,
        )
    )
    try:
        db.session.commit()
        flash("Report submitted for administrator review.", "success")
    except IntegrityError as error:
        db.session.rollback()
        error_text = str(error.orig)
        if (
            "uq_content_reports_reporter_target" not in error_text
            and "UNIQUE constraint failed: content_reports.reporter_id, "
            "content_reports.target_type, content_reports.target_id" not in error_text
        ):
            raise
        flash("You have already reported this item.", "info")
    return redirect(_target_url(target_type, target_id))
