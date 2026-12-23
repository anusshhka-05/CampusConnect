"""Safe, idempotent Phase 2 SQLite migration script.

Updates the `applications` table to:
1. Expand the `status` CHECK constraint to include 'Shortlisted' and
   'Interview Scheduled' (mapping any legacy 'Interview' rows).
2. Add the nullable `interview_date` DATE column.

All existing users, internships, applications, and other tables are preserved.

Usage:
    .\\.venv\\Scripts\\python.exe scripts/migrate_phase2.py
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app


def migrate_phase2_sqlite(db_path: Path) -> bool:
    """Safely migrate `applications` table if it uses the Phase 0/1 schema.

    Returns True if a migration was applied, False if already up to date.
    """
    if not db_path.exists():
        print(f"Database not found at {db_path}; nothing to migrate.")
        return False

    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        row = cursor.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='applications'"
        ).fetchone()
        if row is None:
            print("`applications` table does not exist yet; run scripts/init_db.py first.")
            return False

        table_sql = row[0] or ""
        columns = {
            info[1]
            for info in cursor.execute("PRAGMA table_info(applications)").fetchall()
        }

        has_interview_date = "interview_date" in columns
        has_new_statuses = (
            "Shortlisted" in table_sql and "Interview Scheduled" in table_sql
        )

        if has_interview_date and has_new_statuses:
            print("Phase 2 migration already applied; no changes needed.")
            return False

        before_count = cursor.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
        print(f"Migrating `applications` table ({before_count} existing rows)...")

        cursor.execute("PRAGMA foreign_keys=OFF")
        cursor.execute("BEGIN TRANSACTION")
        try:
            cursor.execute(
                """
                CREATE TABLE applications_new (
                    id INTEGER NOT NULL PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    internship_id INTEGER NOT NULL,
                    status VARCHAR(30) NOT NULL DEFAULT 'Saved',
                    notes TEXT,
                    applied_at DATETIME,
                    interview_date DATE,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL,
                    CONSTRAINT uq_user_internship_application UNIQUE (user_id, internship_id),
                    CONSTRAINT ck_applications_status CHECK (
                        status IN (
                            'Saved',
                            'Applied',
                            'Shortlisted',
                            'Interview Scheduled',
                            'Selected',
                            'Rejected'
                        )
                    ),
                    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
                    FOREIGN KEY(internship_id) REFERENCES internships (id) ON DELETE CASCADE
                )
                """
            )

            interview_expr = "interview_date" if has_interview_date else "NULL"
            cursor.execute(
                f"""
                INSERT INTO applications_new (
                    id, user_id, internship_id, status, notes,
                    applied_at, interview_date, created_at, updated_at
                )
                SELECT
                    id,
                    user_id,
                    internship_id,
                    CASE WHEN status = 'Interview' THEN 'Interview Scheduled' ELSE status END,
                    notes,
                    applied_at,
                    {interview_expr},
                    created_at,
                    updated_at
                FROM applications
                """
            )

            after_count = cursor.execute(
                "SELECT COUNT(*) FROM applications_new"
            ).fetchone()[0]
            if after_count != before_count:
                raise RuntimeError(
                    f"Row count mismatch during migration: before={before_count}, after={after_count}"
                )

            cursor.execute("DROP TABLE applications")
            cursor.execute("ALTER TABLE applications_new RENAME TO applications")

            # Recreate SQLAlchemy indexes
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS ix_applications_user_id ON applications (user_id)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS ix_applications_internship_id ON applications (internship_id)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS ix_applications_status ON applications (status)"
            )

            fk_errors = cursor.execute("PRAGMA foreign_key_check").fetchall()
            if fk_errors:
                raise RuntimeError(f"Foreign key check failed after migration: {fk_errors}")

            conn.commit()
            print(f"Phase 2 migration complete ({after_count} rows preserved).")
            return True
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        conn.close()


if __name__ == "__main__":
    app = create_app()
    uri = app.config["SQLALCHEMY_DATABASE_URI"]
    if not uri.startswith("sqlite:///"):
        raise SystemExit(
            f"This helper script handles local SQLite databases only (got: {uri})."
        )
    sqlite_file = Path(uri.replace("sqlite:///", "", 1))
    migrate_phase2_sqlite(sqlite_file)
