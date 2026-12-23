"""Phase 2 tests: internship discovery, application tracking, and administration."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

from app.extensions import db
from app.models import Application, Internship, Notification, User
from app.services.matching import compute_skill_match, get_recommended_internships
from scripts.migrate_phase2 import migrate_phase2_sqlite


def _create_user(
    db_session, email: str, role: str = "student", full_name: str = "Test User"
) -> User:
    user = User(
        full_name=full_name,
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


def _internship(
    db_session,
    title: str,
    *,
    active: bool = True,
    deadline: date | None = None,
    stipend: str | None = None,
    work_mode: str = "Remote",
    skills: str | None = None,
) -> Internship:
    item = Internship(
        title=title,
        company=f"{title} Co",
        location="Remote",
        work_mode=work_mode,
        stipend=stipend,
        description=f"Description for {title} internship.",
        required_skills=skills,
        deadline=deadline,
        is_demo=False,
        is_active=active,
    )
    db_session.add(item)
    db_session.commit()
    return item


def test_internship_search_filters_and_hides_inactive_listings(client, db_session):
    match = _internship(
        db_session,
        "Python Backend Intern",
        deadline=date.today() + timedelta(days=10),
        stipend="₹12,000 / month",
        skills="Python, Flask",
    )
    _internship(db_session, "JavaScript Design Intern", stipend="Unpaid", work_mode="Hybrid")
    _internship(db_session, "Python Archived Intern", active=False)

    response = client.get(
        "/internships/?q=python&work_mode=Remote&status=open&stipend=10000"
    )
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert match.title in html
    assert "JavaScript Design Intern" not in html
    assert "Python Archived Intern" not in html
    assert "Showing <strong>1</strong> of <strong>1</strong>" in html


def test_save_unsave_apply_and_expired_application_rules(client, db_session):
    user = _create_user(db_session, "student@example.edu")
    open_listing = _internship(
        db_session, "Open Python Intern", deadline=date.today() + timedelta(days=5)
    )
    expired_listing = _internship(
        db_session, "Expired Python Intern", deadline=date.today() - timedelta(days=1)
    )
    _login(client, user.email)

    save_url = f"/internships/{open_listing.id}/save"
    assert client.post(save_url).status_code == 302
    assert client.post(save_url).status_code == 302
    saved = db_session.scalar(
        db.select(Application).filter_by(user_id=user.id, internship_id=open_listing.id)
    )
    assert saved is not None and saved.status == "Saved"
    assert db.session.scalar(
        db.select(db.func.count(Application.id)).filter_by(
            user_id=user.id, internship_id=open_listing.id
        )
    ) == 1

    assert client.post(f"/internships/{open_listing.id}/apply").status_code == 302
    db_session.refresh(saved)
    assert saved.status == "Applied"
    assert saved.applied_at is not None
    assert db_session.scalar(
        db.select(Notification).filter_by(user_id=user.id)
    ) is not None

    assert client.post(f"/internships/{open_listing.id}/unsave").status_code == 302
    assert db_session.get(Application, saved.id) is not None

    assert client.post(f"/internships/{expired_listing.id}/apply").status_code == 302
    assert db_session.scalar(
        db.select(Application).filter_by(
            user_id=user.id, internship_id=expired_listing.id
        )
    ) is None


def test_application_tracker_enforces_ownership_and_updates_owned_records(
    client, db_session
):
    alice = _create_user(db_session, "alice@example.edu", full_name="Alice")
    bob = _create_user(db_session, "bob@example.edu", full_name="Bob")
    alice_listing = _internship(db_session, "Alice Internship")
    bob_listing = _internship(db_session, "Bob Internship")
    alice_app = Application(user_id=alice.id, internship_id=alice_listing.id, status="Saved")
    bob_app = Application(user_id=bob.id, internship_id=bob_listing.id, status="Saved")
    db_session.add_all([alice_app, bob_app])
    db_session.commit()

    _login(client, alice.email)
    response = client.get("/applications/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert alice_listing.title in html
    assert bob_listing.title not in html
    assert client.get(f"/applications/{bob_app.id}/edit").status_code == 403
    assert client.post(f"/applications/{bob_app.id}/delete").status_code == 403

    response = client.post(
        f"/applications/{alice_app.id}/edit",
        data={
            "status": "Interview Scheduled",
            "applied_date": "2026-12-01",
            "interview_date": "2026-12-30",
            "notes": "Prepare system design notes.",
            "submit": "Save Tracking Update",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    db_session.refresh(alice_app)
    assert alice_app.status == "Interview Scheduled"
    assert alice_app.applied_date == date(2026, 12, 1)
    assert alice_app.interview_date == date(2026, 12, 30)
    assert alice_app.notes == "Prepare system design notes."
    assert db_session.get(Application, bob_app.id) is not None


def test_admin_listing_routes_require_role_and_validate_external_urls(client, db_session):
    _create_user(db_session, "student@example.edu")
    admin = _create_user(db_session, "admin@example.edu", role="admin")
    assert client.get("/admin/internships/").status_code == 302

    _login(client, "student@example.edu")
    assert client.get("/admin/internships/").status_code == 403
    client.post("/auth/logout")

    _login(client, admin.email)
    invalid = client.post(
        "/admin/internships/new",
        data={
            "title": "Secure Backend Intern",
            "company": "Example Company",
            "location": "Remote",
            "work_mode": "Remote",
            "description": "A sufficiently long internship description.",
            "external_url": "javascript:alert(1)",
        },
    )
    assert invalid.status_code == 200
    assert "valid URL starting with http://" in invalid.get_data(as_text=True)
    assert db_session.scalar(db.select(db.func.count(Internship.id))) == 0

    created = client.post(
        "/admin/internships/new",
        data={
            "title": "Secure Backend Intern",
            "company": "Example Company",
            "location": "Remote",
            "work_mode": "Remote",
            "description": "A sufficiently long internship description.",
            "external_url": "https://example.com/apply",
            "required_skills": "Python, Flask",
            "is_active": "y",
        },
        follow_redirects=True,
    )
    assert created.status_code == 200
    listing = db_session.scalar(
        db.select(Internship).filter_by(title="Secure Backend Intern")
    )
    assert listing is not None
    assert listing.created_by_id == admin.id
    assert client.post(f"/admin/internships/{listing.id}/toggle").status_code == 302
    db_session.refresh(listing)
    assert listing.is_active is False


def test_skill_matching_and_recommendations_are_deterministic(db_session):
    best = _internship(db_session, "Python Role", skills="Python, Flask")
    other = _internship(db_session, "Java Role", skills="Java")
    no_skills = _internship(db_session, "Open Role")

    result = compute_skill_match(["py"], best)
    assert result.score == 50
    assert result.matched_skills == ["Python"]
    assert result.missing_skills == ["Flask"]
    assert compute_skill_match([], no_skills).score is None

    ranked = get_recommended_internships(["Python"], [other, best, no_skills])
    assert [item.title for item, _match in ranked] == [
        "Python Role",
        "Java Role",
        "Open Role",
    ]


def test_phase2_sqlite_migration_preserves_rows_and_is_idempotent(tmp_path):
    database = tmp_path / "legacy.sqlite"
    conn = sqlite3.connect(database)
    conn.executescript(
        """
        PRAGMA foreign_keys=ON;
        CREATE TABLE users (id INTEGER PRIMARY KEY);
        CREATE TABLE internships (id INTEGER PRIMARY KEY);
        CREATE TABLE applications (
            id INTEGER NOT NULL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            internship_id INTEGER NOT NULL REFERENCES internships(id) ON DELETE CASCADE,
            status VARCHAR(30) NOT NULL DEFAULT 'Saved',
            notes TEXT,
            applied_at DATETIME,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL,
            CONSTRAINT uq_user_internship_application UNIQUE (user_id, internship_id),
            CONSTRAINT ck_applications_status CHECK (
                status IN ('Saved', 'Applied', 'Interview', 'Selected', 'Rejected')
            )
        );
        INSERT INTO users VALUES (1);
        INSERT INTO internships VALUES (1);
        INSERT INTO applications VALUES (
            1, 1, 1, 'Interview', 'Legacy note', NULL, '2026-01-01', '2026-01-01'
        );
        """
    )
    conn.close()

    assert migrate_phase2_sqlite(database) is True
    conn = sqlite3.connect(database)
    row = conn.execute(
        "SELECT id, status, notes, interview_date FROM applications"
    ).fetchone()
    assert row == (1, "Interview Scheduled", "Legacy note", None)
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    conn.close()
    assert migrate_phase2_sqlite(database) is False
