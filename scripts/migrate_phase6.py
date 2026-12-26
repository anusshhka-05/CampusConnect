"""Idempotent SQLite upgrade for Phase 6 moderation.

Usage:
    .\\.venv\\Scripts\\python.exe scripts/migrate_phase6.py
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app

CONTENT_TABLES = ("teams", "resources", "internships", "events")
REQUIRED_TABLES = ("users", *CONTENT_TABLES)


def migrate_phase6_sqlite(db_path: Path) -> bool:
    """Create the report table and default-visible moderation flags safely."""
    if not db_path.is_file():
        raise FileNotFoundError(
            f"Database not found at {db_path}; run scripts/init_db.py first."
        )

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        missing = sorted(set(REQUIRED_TABLES) - tables)
        if missing:
            raise RuntimeError(
                "Required Phase 0–4 tables are missing: "
                + ", ".join(missing)
                + ". Run scripts/init_db.py and earlier migrations first."
            )

        row_counts = {
            table: conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            for table in tables
            if table != "sqlite_sequence"
        }
        changed = False
        committed = False
        conn.execute("BEGIN IMMEDIATE")
        try:
            existing_indexes = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='index'"
                ).fetchall()
            }
            for table in CONTENT_TABLES:
                columns = {
                    row[1]
                    for row in conn.execute(
                        f'PRAGMA table_info("{table}")'
                    ).fetchall()
                }
                if "is_moderated_hidden" not in columns:
                    conn.execute(
                        f"""
                        ALTER TABLE "{table}"
                        ADD COLUMN is_moderated_hidden BOOLEAN NOT NULL DEFAULT 0
                        CHECK (is_moderated_hidden IN (0, 1))
                        """
                    )
                    changed = True

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS content_reports (
                    id INTEGER PRIMARY KEY,
                    reporter_id INTEGER NULL
                        REFERENCES users(id) ON DELETE SET NULL,
                    target_type VARCHAR(20) NOT NULL
                        CHECK (target_type IN ('team', 'resource', 'internship', 'event')),
                    target_id INTEGER NOT NULL CHECK (target_id > 0),
                    reason VARCHAR(40) NOT NULL
                        CHECK (reason IN (
                            'Spam',
                            'Inappropriate content',
                            'Misleading information',
                            'Copyright concern',
                            'Other'
                        )),
                    details VARCHAR(1000) NULL
                        CHECK (details IS NULL OR length(details) <= 1000),
                    status VARCHAR(20) NOT NULL DEFAULT 'Pending'
                        CHECK (status IN ('Pending', 'Resolved', 'Dismissed')),
                    reviewer_note VARCHAR(1000) NULL
                        CHECK (reviewer_note IS NULL OR length(reviewer_note) <= 1000),
                    moderation_action VARCHAR(20) NULL
                        CHECK (moderation_action IS NULL OR moderation_action IN ('Hidden', 'Restored')),
                    reviewed_by_id INTEGER NULL
                        REFERENCES users(id) ON DELETE SET NULL,
                    created_at DATETIME NOT NULL,
                    reviewed_at DATETIME NULL,
                    CONSTRAINT uq_content_reports_reporter_target
                        UNIQUE (reporter_id, target_type, target_id)
                )
                """
            )
            index_statements = (
                "CREATE INDEX IF NOT EXISTS ix_content_reports_reporter_id "
                "ON content_reports (reporter_id)",
                "CREATE INDEX IF NOT EXISTS ix_content_reports_reviewed_by_id "
                "ON content_reports (reviewed_by_id)",
                "CREATE INDEX IF NOT EXISTS ix_content_reports_status "
                "ON content_reports (status)",
                "CREATE INDEX IF NOT EXISTS ix_content_reports_status_created "
                "ON content_reports (status, created_at)",
                "CREATE INDEX IF NOT EXISTS ix_content_reports_target "
                "ON content_reports (target_type, target_id)",
            )
            if any(
                name not in existing_indexes
                for name in (
                    "ix_content_reports_reporter_id",
                    "ix_content_reports_reviewed_by_id",
                    "ix_content_reports_status",
                    "ix_content_reports_status_created",
                    "ix_content_reports_target",
                )
            ):
                changed = True
            for statement in index_statements:
                conn.execute(statement)

            after_counts = {
                table: conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                for table in row_counts
            }
            if after_counts != row_counts:
                raise RuntimeError("An existing table's row count changed.")

            foreign_key_errors = conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()
            if foreign_key_errors:
                raise RuntimeError(
                    "Foreign-key verification failed after Phase 6 migration."
                )
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                raise RuntimeError("SQLite integrity verification failed.")

            conn.commit()
            committed = True
        finally:
            if not committed:
                conn.rollback()

        if changed or "content_reports" not in tables:
            print("Phase 6 migration complete; existing records were preserved.")
            return True
        print("Phase 6 migration already applied; no schema changes were needed.")
        return False
    finally:
        conn.close()


if __name__ == "__main__":
    app = create_app()
    database_uri = app.config["SQLALCHEMY_DATABASE_URI"]
    if not database_uri.startswith("sqlite:///"):
        raise SystemExit(
            f"This helper supports local SQLite databases only (got: {database_uri})."
        )
    database_path = Path(database_uri.replace("sqlite:///", "", 1))
    migrate_phase6_sqlite(database_path)
