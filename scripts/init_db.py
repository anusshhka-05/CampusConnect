"""Database initialization script for CampusConnect.

Usage:
    python scripts/init_db.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure the project root is importable when running this script directly.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import inspect

from app import create_app
from app.extensions import db


def init_database(config_name: str | None = None) -> list[str]:
    """Create all database tables defined in app.models and return table names."""
    app = create_app(config_name)
    with app.app_context():
        db.create_all()
        tables = sorted(inspect(db.engine).get_table_names())
        print(f"Database initialized at: {app.config['SQLALCHEMY_DATABASE_URI']}")
        print(f"Tables ready ({len(tables)}): {', '.join(tables)}")
        return tables


if __name__ == "__main__":
    init_database()
