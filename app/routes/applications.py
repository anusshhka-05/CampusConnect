"""Dedicated Application Tracker routes (strict per-user ownership)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from app.extensions import db
from app.forms.internship import ApplicationUpdateForm
from app.models import (
    ACTIVE_APPLICATION_STATUSES,
    APPLICATION_STATUSES,
    Application,
    Internship,
)

applications_bp = Blueprint("applications", __name__, url_prefix="/applications")


@applications_bp.route("/")
@login_required
def index():
    """Display the logged-in student's tracked applications and analytics."""
    status_filter = (request.args.get("status") or "").strip()

    # Live status distribution for KPI cards & Chart.js
    status_counts = {status: 0 for status in APPLICATION_STATUSES}
    rows = db.session.execute(
        db.select(Application.status, func.count(Application.id))
        .filter(Application.user_id == current_user.id)
        .group_by(Application.status)
    ).all()
    for status, count in rows:
        if status in status_counts:
            status_counts[status] = int(count)

    total_count = sum(status_counts.values())
    active_count = sum(status_counts[s] for s in ACTIVE_APPLICATION_STATUSES)

    # Filtered application list
    stmt = (
        db.select(Application)
        .join(Internship)
        .filter(
            Application.user_id == current_user.id,
            Internship.is_moderated_hidden.is_(False),
        )
        .order_by(Application.updated_at.desc())
    )
    if status_filter in APPLICATION_STATUSES:
        stmt = stmt.filter(Application.status == status_filter)
    else:
        status_filter = ""

    applications = db.session.scalars(stmt).all()

    # Upcoming deadlines for this student's Saved or Active tracked items
    today = date.today()
    upcoming_deadlines = db.session.scalars(
        db.select(Application)
        .join(Internship)
        .filter(
            Application.user_id == current_user.id,
            Application.status.in_(("Saved", "Applied", "Shortlisted", "Interview Scheduled")),
            Internship.is_moderated_hidden.is_(False),
            Internship.deadline.is_not(None),
            Internship.deadline >= today,
            Internship.deadline <= today + timedelta(days=45),
        )
        .order_by(Internship.deadline.asc())
        .limit(5)
    ).all()

    return render_template(
        "applications/index.html",
        applications=applications,
        status_filter=status_filter,
        statuses=APPLICATION_STATUSES,
        status_counts=status_counts,
        total_count=total_count,
        active_count=active_count,
        upcoming_deadlines=upcoming_deadlines,
        chart_labels=list(APPLICATION_STATUSES),
        chart_values=[status_counts[s] for s in APPLICATION_STATUSES],
    )


@applications_bp.route("/<int:application_id>/edit", methods=["GET", "POST"])
@login_required
def edit(application_id: int):
    """Edit status, dates, and personal notes for one owned application."""
    application = db.session.get(Application, application_id)
    if application is None:
        abort(404)
    if application.user_id != current_user.id:
        abort(403)
    if application.internship.is_moderated_hidden:
        abort(404)

    form = ApplicationUpdateForm(
        status=application.status,
        applied_date=application.applied_date,
        interview_date=application.interview_date,
        notes=application.notes,
    )

    if form.validate_on_submit():
        new_status = form.status.data
        application.status = new_status
        application.notes = (form.notes.data or "").strip() or None
        application.interview_date = form.interview_date.data

        if form.applied_date.data is not None:
            application.applied_at = datetime(
                form.applied_date.data.year,
                form.applied_date.data.month,
                form.applied_date.data.day,
                tzinfo=timezone.utc,
            )
        elif new_status in ACTIVE_APPLICATION_STATUSES and application.applied_at is None:
            application.applied_at = datetime.now(timezone.utc)
        elif new_status == "Saved" and form.applied_date.data is None:
            application.applied_at = None

        db.session.commit()
        flash("Application tracking details updated.", "success")
        return redirect(url_for("applications.index"))

    return render_template(
        "applications/edit.html",
        application=application,
        form=form,
    )


@applications_bp.route("/<int:application_id>/delete", methods=["POST"])
@login_required
def delete(application_id: int):
    """Delete an application tracking record (ownership enforced)."""
    application = db.session.get(Application, application_id)
    if application is None:
        abort(404)
    if application.user_id != current_user.id:
        abort(403)

    db.session.delete(application)
    db.session.commit()
    flash("Application tracking record removed.", "info")
    return redirect(url_for("applications.index"))
