# CampusConnect Database Schema

This document describes the relational schema used by CampusConnect. SQLite
remains the local-development default; new hosted databases use PostgreSQL
through SQLAlchemy and the `psycopg` driver.

SQLite foreign key enforcement is enabled on every connection via `PRAGMA foreign_keys=ON` inside `app/__init__.py`.

## Entity-Relationship Overview

```mermaid
erDiagram
    users ||--o{ user_skills : "has"
    skills ||--o{ user_skills : "assigned to"
    users ||--o{ applications : "submits"
    internships ||--o{ applications : "receives"
    users ||--o{ teams : "owns"
    users ||--o{ team_members : "requests or joins"
    teams ||--o{ team_members : "includes"
    users ||--o{ team_members : "joins"
    users ||--o{ resources : "uploads"
    users ||--o{ events : "creates"
    users ||--o{ notifications : "receives"
    users ||--o{ internships : "creates"
    users ||--o{ content_reports : "submits or reviews"
```

## Tables

| Table | Purpose | Key Constraints |
| --- | --- | --- |
| `users` | Student and admin accounts + profile fields | Unique `email`; `role IN ('student', 'admin')`; `semester` 1–8 or NULL |
| `skills` | Canonical catalog of technical/soft skills | Unique `name` |
| `user_skills` | Maps users to skills with proficiency level | Unique `(user_id, skill_id)`; `proficiency IN ('Beginner', 'Intermediate', 'Advanced')` |
| `internships` | Internship opportunity listings (`is_demo` flags fictional listings) | `work_mode IN ('Remote', 'Hybrid', 'On-site')`; `is_moderated_hidden` defaults false; FK `created_by_id -> users.id` (`SET NULL`) |
| `applications` | Tracks each student's saved/applied internship status, notes, and dates | Unique `(user_id, internship_id)` prevents duplicates; `status IN ('Saved', 'Applied', 'Shortlisted', 'Interview Scheduled', 'Selected', 'Rejected')`; nullable `interview_date` |
| `teams` | Hackathon/project team listings with event name, skills, description, capacity, and recruiting availability | `max_members` between 2 and 10 (including owner); `is_moderated_hidden` defaults false; FK `owner_id -> users.id` (`CASCADE`) |
| `team_members` | Owner membership, join requests, and accepted memberships | Unique `(team_id, user_id)` prevents duplicate requests; `role IN ('Owner', 'Member')`; `status IN ('Pending', 'Accepted', 'Rejected')`; `joined_at` is set on acceptance |
| `resources` | Privately stored study notes with safe UUID filenames and admin review state | `semester` 1–8; unique `stored_filename`; `file_size >= 0`; `review_status IN ('Pending', 'Approved', 'Rejected')`; `is_moderated_hidden` defaults false; FK `uploader_id -> users.id` (`SET NULL`) |
| `events` | College event listings (`is_demo` flags sample events) | `is_published` controls publication; `is_moderated_hidden` defaults false; FK `created_by_id -> users.id` (`SET NULL`) |
| `notifications` | In-app notifications per user | `category IN ('info', 'deadline', 'team', 'event', 'system')`; FK `user_id -> users.id` (`CASCADE`) |
| `content_reports` | Student reports and admin moderation audit records | Unique `(reporter_id, target_type, target_id)`; supported targets are team/resource/internship/event; constrained reason/status/action values; reporter/reviewer FKs use `SET NULL` |

Resource file bytes live in the configured `UPLOAD_FOLDER` (default: `instance/uploads/`), outside Flask's public `static/` directory. The database stores only the original display name and opaque generated storage name. Public listings and downloads require an `Approved` status; the legacy `is_approved` boolean is kept synchronized by the review routes. Downloads are served by an authenticated route rather than a static URL.

Event category, registration URL, and event date inputs are validated by the application. Only admins can create or modify events. Public event queries and detail routes exclude drafts; admins may view drafts for management.

`content_reports.target_type` and `target_id` form a validated polymorphic reference; the target record is checked in the service layer because SQLite cannot express a foreign key across multiple target tables. `status` and `created_at` and target indexes support the filtered admin queue. Hiding changes only `is_moderated_hidden`; it does not delete a report, target, upload, or student record.

Hidden content is omitted from student/public searches, direct pages, downloads, dashboards, and AI recommendations. Admin moderation views retain authorized access so content can be reviewed and restored.

## Phase 7 PostgreSQL compatibility

`migrations/versions/51cf50010ffa_initial_phase_0_6_schema.py` is the
versioned Alembic baseline for a **new, empty PostgreSQL database**. Apply it
with `flask --app app:create_app db upgrade` after configuring production
secrets and a TLS-enabled `DATABASE_URL`. Repeating `upgrade` is safe; the
baseline is intentionally not downgradeable because dropping its tables
would delete application data.

The Phase 2, 4, and 6 scripts above are SQLite-specific and remain the local
upgrade path. The Phase 7 baseline does not migrate, attach, or modify the
existing SQLite database. No SQLite-to-PostgreSQL data importer is included;
any future transfer must be separately backed up, explicitly invoked, and
validated before switching a hosted service to the imported database.

Production resource uploads default to disabled because the free Render web
filesystem is ephemeral. Local uploads remain enabled under the private
`instance/uploads` directory. Hosted uploads can only be enabled when
`RESOURCE_UPLOADS_PERSISTENT=true` is deliberately configured alongside a
durable private storage volume. This phase adds no object-storage provider or
database fields.

## Phase 2 SQLite Upgrade

For an existing Phase 0/1 SQLite database, run `python scripts/migrate_phase2.py` after `scripts/init_db.py` and before seeding. The migration expands the application status check, maps legacy `Interview` values to `Interview Scheduled`, adds nullable `interview_date`, and verifies row counts and foreign keys before committing. It is idempotent and only supports local SQLite databases.

## Phase 3 Database Compatibility

The `teams` and `team_members` tables already contain Phase 3's team details, leader/member roles, request status, capacity, and availability columns. No Phase 3 schema migration is required; applying Phase 0–2 databases with the current models preserves all existing team and membership rows.

## Phase 4 SQLite Upgrade

Run `python scripts/migrate_phase4.py` after `scripts/init_db.py` when upgrading an existing SQLite database. The idempotent migration adds the constrained `resources.review_status` column and index without deleting resource rows. Existing `is_approved = 1` records become `Approved`; other legacy records become `Pending` because their prior review decision cannot be distinguished. It verifies row counts and foreign keys before committing. Fresh databases already created with the current models need no schema change; the event model required no Phase 4 migration.

## Phase 5 Database Compatibility

The AI Assistant reads the existing profile, skill, internship, approved-resource, and published-event records. It does not create tables, persist prompts or responses, or require a migration. Gemini receives only per-request consented, minimized profile and selected public internship context; resource/event recommendations are selected locally from eligible records.

## Phase 6 SQLite Upgrade

Back up the local database before upgrading, then run `python scripts/migrate_phase6.py`. The idempotent SQLite-only migration adds `is_moderated_hidden BOOLEAN NOT NULL DEFAULT 0` to teams, resources, internships, and events, plus the constrained `content_reports` table and queue indexes. Existing content remains visible; existing table row counts, foreign keys, and SQLite integrity are checked before commit. Fresh schemas created from current models already include the Phase 6 schema.
