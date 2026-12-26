"""Unified administrator dashboard and content moderation queue."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from sqlalchemy import func

from app.extensions import db, limiter
from app.forms.content_report import ReportReviewForm
from app.models import (
    CONTENT_REPORT_STATUSES,
    CONTENT_REPORT_TARGETS,
    ContentReport,
    Event,
    Internship,
    Resource,
    Team,
)
from app.services.content_moderation import (
    get_report_target,
    get_report_target_title,
)
from app.utils.decorators import admin_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
REPORTS_PER_PAGE = 20


@admin_bp.route("/")
@admin_required
def dashboard():
    pending_reports = db.session.scalar(
        db.select(func.count(ContentReport.id)).filter_by(status="Pending")
    ) or 0
    pending_resources = db.session.scalar(
        db.select(func.count(Resource.id)).filter_by(review_status="Pending")
    ) or 0
    hidden_content = sum(
        (
            db.session.scalar(
                db.select(func.count(model.id)).filter_by(is_moderated_hidden=True)
            )
            or 0
        )
        for model in (Team, Resource, Internship, Event)
    )
    return render_template(
        "admin/dashboard.html",
        pending_reports=pending_reports,
        pending_resources=pending_resources,
        hidden_content=hidden_content,
    )


@admin_bp.route("/reports")
@admin_required
def reports():
    status_filter = (request.args.get("status") or "Pending").strip()
    target_filter = (request.args.get("target_type") or "").strip()
    if status_filter not in CONTENT_REPORT_STATUSES:
        status_filter = ""
    if target_filter not in CONTENT_REPORT_TARGETS:
        target_filter = ""

    stmt = db.select(ContentReport)
    if status_filter:
        stmt = stmt.filter(ContentReport.status == status_filter)
    if target_filter:
        stmt = stmt.filter(ContentReport.target_type == target_filter)
    stmt = stmt.order_by(ContentReport.created_at.desc(), ContentReport.id.desc())
    page = max(1, request.args.get("page", 1, type=int) or 1)
    pagination = db.paginate(
        stmt,
        page=page,
        per_page=REPORTS_PER_PAGE,
        error_out=False,
    )
    titles = {
        report.id: get_report_target_title(report)
        for report in pagination.items
    }
    return render_template(
        "admin/reports.html",
        pagination=pagination,
        target_titles=titles,
        status_filter=status_filter,
        target_filter=target_filter,
        statuses=CONTENT_REPORT_STATUSES,
        target_types=CONTENT_REPORT_TARGETS,
    )


@admin_bp.get("/reports/<int:report_id>")
@admin_required
def report_detail(report_id: int):
    return _render_report_detail(report_id, process=False)


def _render_report_detail(report_id: int, *, process: bool):
    report = db.session.get(ContentReport, report_id)
    if report is None:
        abort(404)
    target = get_report_target(report.target_type, report.target_id)
    allowed_actions = []
    if report.status == "Pending":
        if target is not None:
            if not target.is_moderated_hidden:
                allowed_actions.append(("hide", "Resolve and hide content"))
            allowed_actions.extend(
                [
                    ("resolve", "Resolve without hiding"),
                    ("dismiss", "Dismiss report"),
                ]
            )
        else:
            allowed_actions = [("dismiss", "Dismiss report")]
    elif (
        report.status == "Resolved"
        and target is not None
        and target.is_moderated_hidden
    ):
        allowed_actions = [("restore", "Restore content")]

    form = ReportReviewForm()
    form.action.choices = [("", "Choose a moderation action")] + allowed_actions
    if process and form.validate_on_submit():
        action = form.action.data
        if action == "hide":
            if target is None or target.is_moderated_hidden:
                abort(409)
            target.is_moderated_hidden = True
            report.status = "Resolved"
            report.moderation_action = "Hidden"
        elif action == "resolve":
            report.status = "Resolved"
            report.moderation_action = None
        elif action == "dismiss":
            report.status = "Dismissed"
            report.moderation_action = None
        elif action == "restore":
            if report.status != "Resolved" or target is None or not target.is_moderated_hidden:
                abort(409)
            target.is_moderated_hidden = False
            report.moderation_action = "Restored"
            report.status = "Resolved"
        else:
            abort(400)

        report.reviewed_by_id = current_user.id
        report.reviewed_at = datetime.now(timezone.utc)
        report.reviewer_note = (form.reviewer_note.data or "").strip() or None
        db.session.commit()
        flash("Moderation decision saved.", "success")
        return redirect(url_for("admin.report_detail", report_id=report.id))

    return render_template(
        "admin/report_detail.html",
        report=report,
        target=target,
        target_title=get_report_target_title(report),
        form=form,
    ), 400 if process and request.method == "POST" else 200


@admin_bp.post("/reports/<int:report_id>/review")
@admin_required
@limiter.limit(
    lambda: current_app.config.get("RATE_LIMIT_MODERATION", "30 per hour"),
    methods=["POST"],
)
def review_report(report_id: int):
    return _render_report_detail(report_id, process=True)
