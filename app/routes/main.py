"""Core public homepage and health-check routes."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, render_template
from sqlalchemy import func, text

from app.extensions import db
from app.models import Event, Internship, Team, User

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """Render the responsive CampusConnect homepage with live summary counts."""
    now = datetime.now(timezone.utc)
    stats = {
        "students": db.session.scalar(
            db.select(func.count(User.id)).filter_by(role="student")
        )
        or 0,
        "internships": db.session.scalar(
            db.select(func.count(Internship.id)).filter(
                Internship.is_active.is_(True),
                Internship.is_moderated_hidden.is_(False),
            )
        )
        or 0,
        "teams": db.session.scalar(
            db.select(func.count(Team.id)).filter(
                Team.is_open.is_(True),
                Team.is_moderated_hidden.is_(False),
            )
        )
        or 0,
        "events": db.session.scalar(
            db.select(func.count(Event.id)).filter(
                Event.is_published.is_(True),
                Event.is_moderated_hidden.is_(False),
                Event.event_date >= now,
            )
        )
        or 0,
    }
    return render_template("index.html", stats=stats)


@main_bp.route("/health")
def health():
    """Return non-sensitive application readiness and database status."""
    try:
        db.session.execute(text("SELECT 1"))
        db_status = "connected"
        http_code = 200
    except Exception:
        db.session.rollback()
        current_app.logger.warning("Database health check failed.")
        db_status = "error"
        http_code = 503

    return (
        jsonify(
            {
                "status": "ok" if db_status == "connected" else "error",
                "app": "CampusConnect",
                "phase": 7,
                "security_moderation_phase": 6,
                "database": db_status,
            }
        ),
        http_code,
    )
