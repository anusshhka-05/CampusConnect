"""Phase 6 tests: rate limits, security controls, and content moderation."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import inspect

from app import create_app
from app.config import TestingConfig
from app.extensions import db
from app.models import ContentReport, Event, Internship, Resource, Team, User
from scripts.migrate_phase6 import migrate_phase6_sqlite


def _user(db_session, email: str, role: str = "student") -> User:
    user = User(
        full_name=email.split("@")[0].title(),
        email=email,
        role=role,
        branch="Computer Science",
        semester=4,
    )
    user.set_password("SecurePass123!")
    db_session.add(user)
    db_session.commit()
    return user


def _login(client, email: str) -> None:
    response = client.post(
        "/auth/login",
        data={"email": email, "password": "SecurePass123!"},
    )
    assert response.status_code == 302


def _content(db_session, owner: User):
    team = Team(
        name="Reported Team",
        description="A team with a useful project description.",
        required_skills="Python",
        max_members=4,
        owner_id=owner.id,
    )
    resource = Resource(
        title="Reported Resource",
        description="Approved study notes.",
        subject="Databases",
        semester=4,
        original_filename="notes.txt",
        stored_filename="a" * 32 + ".txt",
        file_size=5,
        file_type="txt",
        uploader_id=owner.id,
        review_status="Approved",
        is_approved=True,
    )
    internship = Internship(
        title="Reported Internship",
        company="Example Co.",
        location="Remote",
        work_mode="Remote",
        description="A student internship listing.",
        required_skills="Python",
        deadline=date.today() + timedelta(days=30),
        is_active=True,
        created_by_id=owner.id,
    )
    event = Event(
        title="Reported Event",
        description="A published campus workshop.",
        category="Workshop",
        event_date=datetime.now(timezone.utc) + timedelta(days=5),
        location="Innovation Hall",
        organizer="Student Council",
        registration_url="https://events.example.edu/register",
        created_by_id=owner.id,
        is_published=True,
    )
    db_session.add_all([team, resource, internship, event])
    db_session.commit()
    return team, resource, internship, event


def test_security_headers_and_admin_routes_are_authorized(client, db_session):
    student = _user(db_session, "phase6-student@example.edu")
    response = client.get("/admin/")
    assert response.status_code == 302
    _login(client, student.email)
    assert client.get("/admin/").status_code == 403

    home = client.get("/")
    assert home.headers["X-Content-Type-Options"] == "nosniff"
    assert home.headers["X-Frame-Options"] == "DENY"
    assert home.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "default-src 'self'" in home.headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in home.headers["Content-Security-Policy"]


def test_rate_limit_returns_branded_429(monkeypatch):
    monkeypatch.setattr(TestingConfig, "RATELIMIT_ENABLED", True)
    monkeypatch.setattr(TestingConfig, "RATE_LIMIT_LOGIN", "2 per minute")
    rate_limited_app = create_app("testing")
    with rate_limited_app.app_context():
        db.create_all()
    try:
        client = rate_limited_app.test_client()
        for _ in range(2):
            client.post(
                "/auth/login",
                data={"email": "unknown@example.edu", "password": "not-correct"},
            )
        limited = client.post(
            "/auth/login",
            data={"email": "unknown@example.edu", "password": "not-correct"},
        )
        assert limited.status_code == 429
        assert "Too Many Requests" in limited.get_data(as_text=True)
    finally:
        with rate_limited_app.app_context():
            db.session.remove()
            db.drop_all()


def test_rate_limits_cover_registration_assistant_upload_join_and_reports(
    monkeypatch,
):
    monkeypatch.setattr(TestingConfig, "RATELIMIT_ENABLED", True)
    for setting in (
        "RATE_LIMIT_REGISTER",
        "RATE_LIMIT_ASSISTANT",
        "RATE_LIMIT_UPLOAD",
        "RATE_LIMIT_TEAM_JOIN",
        "RATE_LIMIT_REPORT",
    ):
        monkeypatch.setattr(TestingConfig, setting, "1 per minute")
    rate_limited_app = create_app("testing")
    with rate_limited_app.app_context():
        db.create_all()
        owner = _user(db.session, "limits-owner@example.edu")
        student = _user(db.session, "limits-student@example.edu")
        team, *_ = _content(db.session, owner)
        student_email = student.email
        team_id = team.id

    try:
        client = rate_limited_app.test_client()
        _login(client, student_email)

        protected_posts = [
            ("/auth/register", {}),
            ("/assistant/", {"task": "career_roadmap", "question": "Help me plan."}),
            ("/resources/upload", {}),
            (f"/teams/{team_id}/request", {}),
            (f"/reports/team/{team_id}", {"reason": "Spam"}),
        ]
        for path, data in protected_posts:
            first = client.post(path, data=data)
            assert first.status_code != 429
            limited = client.post(path, data=data)
            assert limited.status_code == 429, path
    finally:
        with rate_limited_app.app_context():
            db.session.remove()
            db.drop_all()


def test_students_can_report_all_supported_public_content_once(
    client, db_session
):
    owner = _user(db_session, "content-owner@example.edu")
    reporter = _user(db_session, "content-reporter@example.edu")
    team, resource, internship, event = _content(db_session, owner)
    _login(client, reporter.email)

    targets = [
        ("team", team),
        ("resource", resource),
        ("internship", internship),
        ("event", event),
    ]
    for target_type, target in targets:
        response = client.post(
            f"/reports/{target_type}/{target.id}",
            data={"reason": "Misleading information", "details": "Please review."},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert "Report submitted for administrator review" in response.get_data(as_text=True)

    assert db_session.scalar(db.select(db.func.count(ContentReport.id))) == 4
    duplicate = client.post(
        f"/reports/team/{team.id}",
        data={"reason": "Spam"},
        follow_redirects=True,
    )
    assert "already reported this item" in duplicate.get_data(as_text=True)
    assert db_session.scalar(db.select(db.func.count(ContentReport.id))) == 4
    assert db_session.scalar(db.select(ContentReport).filter_by(target_type="event")).reason == "Misleading information"


def test_reports_reject_self_report_admin_invalid_and_hidden_targets(
    client, db_session
):
    owner = _user(db_session, "report-owner@example.edu")
    student = _user(db_session, "report-student@example.edu")
    admin = _user(db_session, "report-admin@example.edu", role="admin")
    team, resource, internship, event = _content(db_session, owner)

    _login(client, owner.email)
    self_report = client.post(
        f"/reports/team/{team.id}", data={"reason": "Spam"}
    )
    assert self_report.status_code == 403
    assert client.post("/reports/unknown/1", data={"reason": "Spam"}).status_code == 404
    assert client.post("/reports/event/9999", data={"reason": "Spam"}).status_code == 404

    team.is_moderated_hidden = True
    db_session.commit()
    assert client.post(
        f"/reports/team/{team.id}", data={"reason": "Spam"}
    ).status_code == 404
    client.post("/auth/logout")

    _login(client, admin.email)
    assert client.post(
        f"/reports/event/{event.id}", data={"reason": "Spam"}
    ).status_code == 403
    assert client.post(
        f"/reports/resource/{resource.id}", data={"reason": ""}
    ).status_code == 403  # Admins cannot submit reports.

    client.post("/auth/logout")
    _login(client, student.email)
    invalid_reason = client.post(
        f"/reports/internship/{internship.id}", data={"reason": "not-a-reason"}
    )
    assert invalid_reason.status_code == 302
    assert db_session.scalar(db.select(ContentReport)) is None
    too_long = client.post(
        f"/reports/event/{event.id}",
        data={"reason": "Other", "details": "x" * 1001},
    )
    assert too_long.status_code == 302
    assert db_session.scalar(db.select(ContentReport)) is None


def test_admin_can_hide_and_restore_reported_content(client, db_session):
    owner = _user(db_session, "moderation-owner@example.edu")
    reporter = _user(db_session, "moderation-reporter@example.edu")
    admin = _user(db_session, "moderation-admin@example.edu", role="admin")
    team, _resource, _internship, _event = _content(db_session, owner)

    _login(client, reporter.email)
    client.post(
        f"/reports/team/{team.id}",
        data={"reason": "Inappropriate content", "details": "<script>alert(1)</script>"},
    )
    report = db_session.scalar(db.select(ContentReport))
    assert report is not None
    client.post("/auth/logout")

    _login(client, admin.email)
    assert client.get("/admin/").status_code == 200
    queue = client.get("/admin/reports?status=Pending&target_type=team")
    assert queue.status_code == 200
    assert "Reported Team" in queue.get_data(as_text=True)
    detail = client.get(f"/admin/reports/{report.id}")
    assert detail.status_code == 200
    assert "<script>alert(1)</script>" not in detail.get_data(as_text=True)
    assert "&lt;script&gt;" in detail.get_data(as_text=True)

    hidden = client.post(
        f"/admin/reports/{report.id}/review",
        data={"action": "hide", "reviewer_note": "Hidden pending investigation."},
    )
    assert hidden.status_code == 302
    db_session.refresh(team)
    db_session.refresh(report)
    assert team.is_moderated_hidden is True
    assert (report.status, report.moderation_action) == ("Resolved", "Hidden")
    assert report.reviewed_by_id == admin.id
    assert "Hidden" in client.get(
        f"/admin/reports/{report.id}"
    ).get_data(as_text=True)

    client.post("/auth/logout")
    _login(client, reporter.email)
    assert client.get(f"/teams/{team.id}").status_code == 404
    assert team.name not in client.get("/teams/?availability=all").get_data(as_text=True)
    client.post("/auth/logout")

    _login(client, admin.email)
    restore = client.post(
        f"/admin/reports/{report.id}/review",
        data={"action": "restore", "reviewer_note": "Reviewed and restored."},
    )
    assert restore.status_code == 302
    db_session.refresh(team)
    db_session.refresh(report)
    assert team.is_moderated_hidden is False
    assert report.moderation_action == "Restored"
    assert "Restored" in client.get(
        f"/admin/reports/{report.id}"
    ).get_data(as_text=True)
    assert client.get(f"/teams/{team.id}").status_code == 200


def test_hidden_content_is_excluded_from_public_routes_downloads_and_ai(
    client, db_session
):
    owner = _user(db_session, "hidden-owner@example.edu")
    student = _user(db_session, "hidden-student@example.edu")
    team, resource, internship, event = _content(db_session, owner)
    for target in (team, resource, internship, event):
        target.is_moderated_hidden = True
    db_session.commit()
    _login(client, student.email)

    assert team.name not in client.get("/teams/?availability=all").get_data(as_text=True)
    assert client.get(f"/teams/{team.id}").status_code == 404
    resources_page = client.get("/resources/").get_data(as_text=True)
    assert resource.title not in resources_page
    assert client.get(f"/resources/{resource.id}/download").status_code == 404
    assert internship.title not in client.get("/internships/").get_data(as_text=True)
    assert client.get(f"/internships/{internship.id}").status_code == 404
    assert event.title not in client.get("/events/?period=all").get_data(as_text=True)
    assert client.get(f"/events/{event.id}").status_code == 404
    dashboard = client.get("/dashboard/").get_data(as_text=True)
    for title in (team.name, resource.title, internship.title, event.title):
        assert title not in dashboard

    from app.services.assistant import (
        _build_recommendations,
        get_eligible_internships,
    )

    eligible = get_eligible_internships()
    assert internship not in eligible
    recommendations = _build_recommendations(student, [], None)
    assert resource not in recommendations.resources
    assert event not in recommendations.events


def test_moderation_rejects_forged_actions_and_non_admin_requests(
    client, db_session
):
    owner = _user(db_session, "forged-owner@example.edu")
    reporter = _user(db_session, "forged-reporter@example.edu")
    team, *_ = _content(db_session, owner)
    _login(client, reporter.email)
    client.post(f"/reports/team/{team.id}", data={"reason": "Other"})
    report = db_session.scalar(db.select(ContentReport))
    client.post("/auth/logout")

    _login(client, reporter.email)
    forbidden = client.post(
        f"/admin/reports/{report.id}/review", data={"action": "hide"}
    )
    assert forbidden.status_code == 403

    admin = _user(db_session, "forged-admin@example.edu", role="admin")
    client.post("/auth/logout")
    _login(client, admin.email)
    invalid = client.post(
        f"/admin/reports/{report.id}/review",
        data={"action": "make-public", "reviewer_note": "Invalid action."},
    )
    assert invalid.status_code == 400
    db_session.refresh(team)
    db_session.refresh(report)
    assert team.is_moderated_hidden is False
    assert report.status == "Pending"


def test_moderation_queue_filters_and_paginates(client, db_session):
    owner = _user(db_session, "queue-owner@example.edu")
    admin = _user(db_session, "queue-admin@example.edu", role="admin")
    team, *_ = _content(db_session, owner)
    reporters = [
        User(
            full_name=f"Reporter {index}",
            email=f"queue-reporter-{index}@example.edu",
            password_hash="unused-test-hash",
            role="student",
        )
        for index in range(21)
    ]
    db_session.add_all(reporters)
    db_session.flush()
    db_session.add_all(
        [
            ContentReport(
                reporter_id=reporter.id,
                target_type="team",
                target_id=team.id,
                reason="Spam",
            )
            for reporter in reporters
        ]
    )
    db_session.commit()
    _login(client, admin.email)

    first_page = client.get("/admin/reports?status=Pending&target_type=team&page=1")
    second_page = client.get("/admin/reports?status=Pending&target_type=team&page=2")
    assert first_page.status_code == second_page.status_code == 200
    assert "Page 1 of 2" in first_page.get_data(as_text=True)
    assert "Page 2 of 2" in second_page.get_data(as_text=True)
    assert "No reports found" in client.get(
        "/admin/reports?target_type=event"
    ).get_data(as_text=True)


def test_report_submission_and_moderation_posts_require_csrf(app, db_session):
    owner = _user(db_session, "csrf-moderation-owner@example.edu")
    team, *_ = _content(db_session, owner)
    app.config["WTF_CSRF_ENABLED"] = True
    client = app.test_client()

    report_response = client.post(
        f"/reports/team/{team.id}", data={"reason": "Spam"}
    )
    review_response = client.post(
        "/admin/reports/1/review", data={"action": "hide"}
    )
    assert report_response.status_code == 400
    assert review_response.status_code == 400
    assert "Security Check Failed" in report_response.get_data(as_text=True)
    assert db_session.scalar(db.select(ContentReport)) is None


def test_phase6_migration_is_additive_idempotent_and_keeps_existing_rows(tmp_path):
    db_path = tmp_path / "legacy-phase6.db"
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        for table in ("teams", "resources", "internships", "events"):
            conn.execute(f'CREATE TABLE "{table}" (id INTEGER PRIMARY KEY, name TEXT)')
            conn.execute(f'INSERT INTO "{table}" (id, name) VALUES (1, ?)', (table,))
        conn.commit()

    assert migrate_phase6_sqlite(db_path) is True
    assert migrate_phase6_sqlite(db_path) is False
    with sqlite3.connect(db_path) as conn:
        for table in ("teams", "resources", "internships", "events"):
            assert conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] == 1
            assert conn.execute(
                f'SELECT is_moderated_hidden FROM "{table}" WHERE id=1'
            ).fetchone()[0] == 0
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='content_reports'"
        ).fetchone() is not None


def test_phase6_migration_refuses_missing_tables_without_mutating_database(tmp_path):
    db_path = tmp_path / "incomplete.db"
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        conn.commit()

    with pytest.raises(RuntimeError, match="Required Phase 0"):
        migrate_phase6_sqlite(db_path)
    with sqlite3.connect(db_path) as conn:
        assert conn.execute(
            "SELECT name FROM sqlite_master WHERE name='content_reports'"
        ).fetchone() is None


def test_schema_includes_moderation_flags_and_report_constraints(db_session):
    tables = inspect(db.engine).get_table_names()
    assert "content_reports" in tables
    for table in ("teams", "resources", "internships", "events"):
        columns = {column["name"] for column in inspect(db.engine).get_columns(table)}
        assert "is_moderated_hidden" in columns
