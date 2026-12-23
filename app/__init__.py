"""CampusConnect application factory."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask
from sqlalchemy import Engine, event

from app.config import CONFIG_BY_NAME
from app.extensions import csrf, db, login_manager

# Load variables from .env during local development (if present)
load_dotenv()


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

    # Ensure instance and upload folders exist
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    # Initialize Flask extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Import models so SQLAlchemy registers every table before create_all()
    from app import models  # noqa: F401
    from app.models import User

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        """Reload the logged-in user from the database on each request."""
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    # Register blueprints (more blueprints will be added in Phases 1-5)
    from app.routes.main import main_bp

    app.register_blueprint(main_bp)

    return app
