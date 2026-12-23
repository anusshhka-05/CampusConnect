"""Core public and health-check routes (Phase 0 foundation)."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template
from sqlalchemy import inspect, text

from app.extensions import db

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """Minimal Phase 0 landing status page (replaced by full homepage in Phase 1)."""
    inspector = inspect(db.engine)
    tables = sorted(inspector.get_table_names())
    return render_template("phase0_status.html", table_count=len(tables), tables=tables)


@main_bp.route("/health")
def health():
    """Simple JSON health check that verifies database connectivity."""
    try:
        db.session.execute(text("SELECT 1"))
        db_status = "connected"
        http_code = 200
    except Exception:
        db_status = "error"
        http_code = 500

    return (
        jsonify(
            {
                "status": "ok" if db_status == "connected" else "error",
                "app": "CampusConnect",
                "phase": 0,
                "database": db_status,
            }
        ),
        http_code,
    )
