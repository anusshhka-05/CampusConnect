"""Personalized student dashboard powered by live database queries."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from app.extensions import db
from app.models import (
    ACTIVE_APPLICATION_STATUSES,
    APPLICATION_STATUSES,
    Application,
    Event,
    Internship,
    Notification,
    Skill,
    Team,
    TeamMember,
    UserSkill,
)
from app.routes.profile import _compute_profile_completion
from app.services.matching import get_recommended_internships

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")


@dashboard_bp.route("/")
@login_required
def index():
    """Render the personalized dashboard from actual database records."""
    today = date.today()
    now = datetime.now(timezone.utc)

    # 1. Application status breakdown for KPI cards & Chart.js
    status_counts = {status: 0 for status in APPLICATION_STATUSES}
    rows = db.session.execute(
        db.select(Application.status, func.count(Application.id))
        .filter(Application.user_id == current_user.id)
        .group_by(Application.status)
    ).all()
    for status, count in rows:
        if status in status_counts:
            status_counts[status] = int(count)

    total_applications = sum(status_counts.values())
    active_applications = sum(status_counts[s] for s in ACTIVE_APPLICATION_STATUSES)

    # Tracked internship IDs (so recommendations exclude already-applied/saved roles)
    tracked_ids = set(
        db.session.scalars(
            db.select(Application.internship_id).filter(
                Application.user_id == current_user.id
            )
        ).all()
    )

    # 2. Saved internships
    saved_applications = db.session.scalars(
        db.select(Application)
        .join(Internship)
        .filter(
            Application.user_id == current_user.id,
            Application.status == "Saved",
            Internship.is_moderated_hidden.is_(False),
        )
        .order_by(Application.created_at.desc())
        .limit(5)
    ).all()

    # 3. Upcoming internship deadlines (next 45 days, active listings)
    upcoming_deadlines = db.session.scalars(
        db.select(Internship)
        .filter(
            Internship.is_active.is_(True),
            Internship.is_moderated_hidden.is_(False),
            Internship.deadline.is_not(None),
            Internship.deadline >= today,
            Internship.deadline <= today + timedelta(days=45),
        )
        .order_by(Internship.deadline.asc())
        .limit(5)
    ).all()

    # 4. Deterministic recommended internships based on student's skills
    student_skill_names = db.session.scalars(
        db.select(Skill.name)
        .join(UserSkill, UserSkill.skill_id == Skill.id)
        .filter(UserSkill.user_id == current_user.id)
    ).all()
    open_internships = db.session.scalars(
        db.select(Internship).filter(
            Internship.is_active.is_(True),
            Internship.is_moderated_hidden.is_(False),
        )
    ).all()
    recommended = get_recommended_internships(
        student_skill_names=student_skill_names,
        internships=open_internships,
        exclude_ids=tracked_ids,
        limit=3,
    )

    # 5. Student's hackathon teams (memberships or owned)
    my_memberships = db.session.scalars(
        db.select(TeamMember)
        .join(Team)
        .filter(
            TeamMember.user_id == current_user.id,
            Team.is_moderated_hidden.is_(False),
        )
        .order_by(TeamMember.created_at.desc())
        .limit(5)
    ).all()

    # 6. Upcoming published college events
    upcoming_events = db.session.scalars(
        db.select(Event)
        .filter(
            Event.is_published.is_(True),
            Event.is_moderated_hidden.is_(False),
            Event.event_date >= now,
        )
        .order_by(Event.event_date.asc())
        .limit(4)
    ).all()

    # 7. Recent notifications
    recent_notifications = db.session.scalars(
        db.select(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(6)
    ).all()
    unread_count = (
        db.session.scalar(
            db.select(func.count(Notification.id)).filter_by(
                user_id=current_user.id, is_read=False
            )
        )
        or 0
    )

    # 8. Profile completion & skill count
    skill_count = len(student_skill_names)
    completion_pct, missing_items = _compute_profile_completion(
        current_user, skill_count
    )

    return render_template(
        "dashboard/index.html",
        status_counts=status_counts,
        total_applications=total_applications,
        active_applications=active_applications,
        saved_applications=saved_applications,
        upcoming_deadlines=upcoming_deadlines,
        recommended_internships=recommended,
        has_student_skills=bool(student_skill_names),
        my_memberships=my_memberships,
        upcoming_events=upcoming_events,
        recent_notifications=recent_notifications,
        unread_count=unread_count,
        skill_count=skill_count,
        completion_pct=completion_pct,
        missing_items=missing_items,
        chart_labels=list(APPLICATION_STATUSES),
        chart_values=[status_counts[s] for s in APPLICATION_STATUSES],
    )


@dashboard_bp.route("/notifications/<int:notification_id>/read", methods=["POST"])
@login_required
def mark_notification_read(notification_id: int):
    """Mark one notification as read (ownership enforced)."""
    notification = db.session.get(Notification, notification_id)
    if notification is None:
        abort(404)
    if notification.user_id != current_user.id:
        abort(403)

    notification.is_read = True
    db.session.commit()
    flash("Notification marked as read.", "info")
    return redirect(url_for("dashboard.index"))


@dashboard_bp.route("/notifications/read-all", methods=["POST"])
@login_required
def mark_all_notifications_read():
    """Mark all of the current user's unread notifications as read."""
    db.session.execute(
        db.update(Notification)
        .filter_by(user_id=current_user.id, is_read=False)
        .values(is_read=True)
    )
    db.session.commit()
    flash("All notifications marked as read.", "info")
    return redirect(url_for("dashboard.index"))
