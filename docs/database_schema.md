# CampusConnect Database Schema

This document describes the relational SQLite schema used in local development (compatible with PostgreSQL in production via SQLAlchemy).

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
```

## Tables

| Table | Purpose | Key Constraints |
| --- | --- | --- |
| `users` | Student and admin accounts + profile fields | Unique `email`; `role IN ('student', 'admin')`; `semester` 1–8 or NULL |
| `skills` | Canonical catalog of technical/soft skills | Unique `name` |
| `user_skills` | Maps users to skills with proficiency level | Unique `(user_id, skill_id)`; `proficiency IN ('Beginner', 'Intermediate', 'Advanced')` |
| `internships` | Internship opportunity listings (`is_demo` flags fictional listings) | `work_mode IN ('Remote', 'Hybrid', 'On-site')`; FK `created_by_id -> users.id` (`SET NULL`) |
| `applications` | Tracks each student's saved/applied internship status, notes, and dates | Unique `(user_id, internship_id)` prevents duplicates; `status IN ('Saved', 'Applied', 'Shortlisted', 'Interview Scheduled', 'Selected', 'Rejected')`; nullable `interview_date` |
| `teams` | Hackathon/project team listings with event name, skills, description, capacity, and recruiting availability | `max_members` between 2 and 10 (including owner); FK `owner_id -> users.id` (`CASCADE`) |
| `team_members` | Owner membership, join requests, and accepted memberships | Unique `(team_id, user_id)` prevents duplicate requests; `role IN ('Owner', 'Member')`; `status IN ('Pending', 'Accepted', 'Rejected')`; `joined_at` is set on acceptance |
| `resources` | Uploaded study notes with safe UUID filenames | `semester` 1–8; unique `stored_filename`; `file_size >= 0`; FK `uploader_id -> users.id` (`SET NULL`) |
| `events` | College event listings (`is_demo` flags sample events) | FK `created_by_id -> users.id` (`SET NULL`) |
| `notifications` | In-app notifications per user | `category IN ('info', 'deadline', 'team', 'event', 'system')`; FK `user_id -> users.id` (`CASCADE`) |

## Planned Additions (Later Phases)

- Content report/moderation table (planned for Phase 4 / Phase 6 admin moderation of reported content).

## Phase 2 SQLite Upgrade

For an existing Phase 0/1 SQLite database, run `python scripts/migrate_phase2.py` after `scripts/init_db.py` and before seeding. The migration expands the application status check, maps legacy `Interview` values to `Interview Scheduled`, adds nullable `interview_date`, and verifies row counts and foreign keys before committing. It is idempotent and only supports local SQLite databases.

## Phase 3 Database Compatibility

The `teams` and `team_members` tables already contain Phase 3's team details, leader/member roles, request status, capacity, and availability columns. No Phase 3 schema migration is required; applying Phase 0–2 databases with the current models preserves all existing team and membership rows.
