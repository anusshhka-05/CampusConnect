"""CampusConnect application factory."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from flask import Flask, g, render_template, request
from flask_login import current_user
from flask_wtf.csrf import CSRFError
from sqlalchemy import Engine, event, func
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from app.config import CONFIG_BY_NAME
from app.extensions import csrf, db, limiter, login_manager, migrate


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    """Turn on SQLite foreign key enforcement for every new connection.

    SQLite disables foreign key checks by default, so enabling this pragma
    ensures cascading deletes and referential integrity actually work locally.
    """
    module_name = dbapi_connection.__class__.__module__
    if "sqlite3" in module_name:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure a new Flask application instance."""
    app = Flask(__name__, instance_relative_config=True)

    selected_name = (
        config_name or os.getenv("FLASK_ENV", "development")
    ).strip().lower()
    config_class = CONFIG_BY_NAME.get(selected_name)
    if config_class is None:
        raise ValueError(
            f"Unknown configuration name: {selected_name!r}. "
            f"Choose from: {', '.join(CONFIG_BY_NAME)}"
        )

    app.config.from_object(config_class)
    config_class.init_app(app)

    @app.before_request
    def set_content_security_policy_nonce() -> None:
        g.content_security_policy_nonce = secrets.token_urlsafe(18)

    # Ensure the private local data folders exist only when uploads are enabled.
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    if app.config["RESOURCE_UPLOADS_ENABLED"]:
        Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    # Initialize Flask extensions
    db.init_app(app)
    migrate.init_app(app, db, compare_type=True)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    if app.config.get("TRUST_PROXY_HEADERS", False):
        app.wsgi_app = ProxyFix(
            app.wsgi_app,
            x_for=1,
            x_proto=1,
            x_host=1,
        )

    # Import models so SQLAlchemy registers every table before create_all()
    from app import models  # noqa: F401
    from app.models import Notification, Team, TeamMember, User

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        """Reload the logged-in user from the database on each request."""
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    @app.context_processor
    def inject_nav_context() -> dict[str, int]:
        """Provide live unread notification badge count to all templates."""
        if current_user.is_authenticated:
            unread = (
                db.session.scalar(
                    db.select(func.count(Notification.id)).filter_by(
                        user_id=current_user.id, is_read=False
                    )
                )
                or 0
            )
            pending_team_requests = (
                db.session.scalar(
                    db.select(func.count(TeamMember.id))
                    .join(Team, Team.id == TeamMember.team_id)
                    .filter(
                        Team.owner_id == current_user.id,
                        TeamMember.status == "Pending",
                        Team.is_moderated_hidden.is_(False),
                    )
                )
                or 0
            )
            return {
                "unread_notifications_count": unread,
                "pending_team_requests": pending_team_requests,
            }
        return {"unread_notifications_count": 0, "pending_team_requests": 0}

    # Register feature blueprints
    from app.routes.admin_internships import admin_internships_bp
    from app.routes.assistant import assistant_bp
    from app.routes.applications import applications_bp
    from app.routes.auth import auth_bp
    from app.routes.admin import admin_bp
    from app.routes.content_reports import content_reports_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.events import events_bp
    from app.routes.internships import internships_bp
    from app.routes.main import main_bp
    from app.routes.profile import profile_bp
    from app.routes.resources import resources_bp
    from app.routes.teams import teams_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(content_reports_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(internships_bp)
    app.register_blueprint(applications_bp)
    app.register_blueprint(admin_internships_bp)
    app.register_blueprint(teams_bp)
    app.register_blueprint(resources_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(assistant_bp)

    # Clean, user-friendly error pages (never expose internal tracebacks)
    @app.errorhandler(CSRFError)
    def handle_csrf_error(_error):
        return (
            render_template(
                "errors/error.html",
                code=400,
                title="Security Check Failed",
                message=(
                    "Your session or form security token expired. Please go back, "
                    "refresh the page, and submit the form again."
                ),
            ),
            400,
        )

    @app.errorhandler(403)
    def handle_forbidden(_error):
        return (
            render_template(
                "errors/error.html",
                code=403,
                title="Access Denied",
                message="You do not have permission to view or modify this item.",
            ),
            403,
        )

    @app.errorhandler(404)
    def handle_not_found(_error):
        return (
            render_template(
                "errors/error.html",
                code=404,
                title="Page Not Found",
                message="We could not find the page or resource you requested.",
            ),
            404,
        )

    @app.errorhandler(413)
    def handle_too_large(_error):
        return (
            render_template(
                "errors/error.html",
                code=413,
                title="Upload Too Large",
                message="The uploaded request exceeds the configured file-size limit.",
            ),
            413,
        )

    @app.errorhandler(429)
    def handle_rate_limit(_error: HTTPException):
        return (
            render_template(
                "errors/error.html",
                code=429,
                title="Too Many Requests",
                message="Please wait a little before trying this action again.",
            ),
            429,
        )

    @app.errorhandler(500)
    def handle_server_error(_error):
        db.session.rollback()
        return (
            render_template(
                "errors/error.html",
                code=500,
                title="Something Went Wrong",
                message="An unexpected error occurred on our side. Please try again shortly.",
            ),
            500,
        )

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'self'; object-src 'none'; "
            "frame-ancestors 'none'; form-action 'self'; "
            "img-src 'self' data:; "
            "font-src 'self' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            f"script-src 'self' 'nonce-{g.content_security_policy_nonce}' "
            "https://cdn.jsdelivr.net; "
            "connect-src 'self'",
        )
        if app.config.get("SESSION_COOKIE_SECURE") and request.is_secure:
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        return response

    return app
