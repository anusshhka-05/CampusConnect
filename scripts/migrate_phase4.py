"""Idempotent SQLite migration for resource review decisions.

Adds a review status to distinguish pending uploads from rejected records.
Existing approved resources remain approved; all other legacy rows become
pending. No resource or file records are deleted.

Usage:
    .\\.venv\\Scripts\\python.exe scripts/migrate_phase4.py
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app


def migrate_phase4_sqlite(db_path: Path) -> bool:
    """Add `resources.review_status`, preserving all existing records."""
    if not db_path.exists():
        raise FileNotFoundError(f"Database not found at {db_path}; run scripts/init_db.py.")

    conn = sqlite3.connect(db_path)
    try:
        table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='resources'"
        ).fetchone()
        if table is None:
            raise RuntimeError("The resources table is missing; run scripts/init_db.py first.")

        columns = {
            row[1] for row in conn.execute("PRAGMA table_info(resources)").fetchall()
        }
        if "review_status" in columns:
            conn.execute(
                "CREATE INDEX IF NOT EXISTS ix_resources_review_status "
                "ON resources (review_status)"
            )
            conn.commit()
            print("Phase 4 resource migration already applied; no changes needed.")
            return False

        before_count = conn.execute("SELECT COUNT(*) FROM resources").fetchone()[0]
        conn.execute("BEGIN IMMEDIATE")
        committed = False
        try:
            conn.execute(
                """
                ALTER TABLE resources
                ADD COLUMN review_status VARCHAR(20) NOT NULL DEFAULT 'Pending'
                CHECK (review_status IN ('Pending', 'Approved', 'Rejected'))
                """
            )
            conn.execute(
                """
                UPDATE resources
                SET review_status = CASE
                    WHEN is_approved = 1 THEN 'Approved'
                    ELSE 'Pending'
                END
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS ix_resources_review_status "
                "ON resources (review_status)"
            )

            after_count = conn.execute(
                "SELECT COUNT(*) FROM resources"
            ).fetchone()[0]
            if after_count != before_count:
                raise RuntimeError(
                    f"Resource row count changed: before={before_count}, after={after_count}"
                )
            foreign_key_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
            if foreign_key_errors:
                raise RuntimeError(
                    f"Foreign key check failed after migration: {foreign_key_errors}"
                )

            conn.commit()
            committed = True
            print(f"Phase 4 migration complete ({after_count} resource rows preserved).")
            return True
        finally:
            if not committed:
                conn.rollback()
    finally:
        conn.close()


if __name__ == "__main__":
    app = create_app()
    database_uri = app.config["SQLALCHEMY_DATABASE_URI"]
    if not database_uri.startswith("sqlite:///"):
        raise SystemExit(
            f"This helper handles local SQLite databases only (got: {database_uri})."
        )
    database_path = Path(database_uri.replace("sqlite:///", "", 1))
    migrate_phase4_sqlite(database_path)
