"""Phase 1 tests: homepage, auth, CSRF, profile, skills, authorization, and dashboard."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from app import create_app
from app.extensions import db
from app.models import (
    Application,
    Event,
    Internship,
    Notification,
    Skill,
    Team,
    TeamMember,
    User,
    UserSkill,
)


def _create_user(
    db_session,
    email: str = "alice@example.edu",
    password: str = "SecurePass123!",
    full_name: str = "Alice Verma",
    role: str = "student",
    is_active: bool = True,
) -> User:
    user = User(
        full_name=full_name,
        email=email,
        role=role,
        branch="Computer Science",
        semester=4,
        is_active_account=is_active,
    )
    user.set_password(password)
    db_session.add(user)
    db_session.commit()
    return user


def _login(client, email: str, password: str):
    return client.post(
        "/auth/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


def test_homepage_shows_live_database_stats(client, db_session):
    _create_user(db_session, email="s1@example.edu")
    db_session.add(
        Internship(
            title="[DEMO] Backend Intern",
            company="DemoCo",
            description="Sample",
            is_demo=True,
            is_active=True,
        )
    )
    db_session.add(
        Event(
            title="[SAMPLE] Workshop",
            description="Sample event",
            category="Workshop",
            event_date=datetime.now(timezone.utc) + timedelta(days=5),
            location="Hall A",
            is_demo=True,
            is_published=True,
        )
    )
    db_session.commit()

    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "CampusConnect" in html
    assert "Live Platform Snapshot" in html


def test_student_registration_creates_hashed_user_and_forces_student_role(client, db_session):
    resp = client.post(
        "/auth/register",
        data={
            "full_name": "Rohan Kulkarni",
            "email": "Rohan.K@Example.EDU",
            "branch": "CSE",
            "semester": "4",
            "password": "StrongPassword9!",
            "confirm_password": "StrongPassword9!",
            # Attempt privilege escalation — must be completely ignored
            "role": "admin",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "Welcome to CampusConnect" in resp.get_data(as_text=True)

    user = db_session.scalar(db.select(User).filter_by(email="rohan.k@example.edu"))
    assert user is not None
    assert user.role == "student"
    assert user.is_admin is False
    assert user.password_hash != "StrongPassword9!"
    assert user.check_password("StrongPassword9!") is True

    # Welcome notification created automatically
    note = db_session.scalar(db.select(Notification).filter_by(user_id=user.id))
    assert note is not None


def test_registration_validation_errors(client, db_session):
    _create_user(db_session, email="existing@example.edu")

    # Duplicate email (case-insensitive)
    r_dup = client.post(
        "/auth/register",
        data={
            "full_name": "Duplicate User",
            "email": "EXISTING@example.edu",
            "password": "ValidPassword1!",
            "confirm_password": "ValidPassword1!",
        },
    )
    assert r_dup.status_code == 400
    assert "already exists" in r_dup.get_data(as_text=True)

    # Weak/mismatched password & bad email
    r_bad = client.post(
        "/auth/register",
        data={
            "full_name": "A",
            "email": "not-an-email",
            "semester": "9",
            "password": "short",
            "confirm_password": "different",
        },
    )
    assert r_bad.status_code == 200
    html = r_bad.get_data(as_text=True)
    assert "valid email" in html
    assert "at least 8 characters" in html
    assert "Passwords must match" in html


def test_login_valid_invalid_and_inactive(client, db_session):
    _create_user(db_session, email="alice@example.edu", password="GoodPassword1!")
    _create_user(
        db_session,
        email="disabled@example.edu",
        password="GoodPassword1!",
        is_active=False,
    )

    # Invalid password
    r_wrong = _login(client, "alice@example.edu", "WrongPassword!")
    assert r_wrong.status_code == 401
    msg_wrong = r_wrong.get_data(as_text=True)
    assert "Invalid email or password." in msg_wrong

    # Nonexistent email returns same generic message
    r_missing = _login(client, "nobody@example.edu", "WrongPassword!")
    assert r_missing.status_code == 401
    assert "Invalid email or password." in r_missing.get_data(as_text=True)

    # Inactive account rejected
    r_inactive = _login(client, "disabled@example.edu", "GoodPassword1!")
    assert r_inactive.status_code == 403

    # Valid login (case-insensitive email)
    r_ok = _login(client, "ALICE@Example.edu", "GoodPassword1!")
    assert r_ok.status_code == 302
    assert "/dashboard/" in r_ok.headers["Location"]


def test_login_prevents_open_redirect(client, db_session):
    _create_user(db_session, email="alice@example.edu", password="GoodPassword1!")

    resp = client.post(
        "/auth/login?next=https://evil.example.com/phish",
        data={"email": "alice@example.edu", "password": "GoodPassword1!"},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert "evil.example.com" not in resp.headers["Location"]
    assert "/dashboard/" in resp.headers["Location"]


def test_protected_routes_redirect_when_logged_out(client):
    for path in ("/dashboard/", "/profile/", "/profile/edit"):
        resp = client.get(path, follow_redirects=False)
        assert resp.status_code == 302
        assert "/auth/login" in resp.headers["Location"]


def test_logout_requires_post_and_clears_session(client, db_session):
    _create_user(db_session, email="alice@example.edu", password="GoodPassword1!")
    _login(client, "alice@example.edu", "GoodPassword1!")

    # GET logout is disallowed (CSRF safety)
    assert client.get("/auth/logout").status_code == 405

    # POST logout signs user out
    resp = client.post("/auth/logout", follow_redirects=False)
    assert resp.status_code == 302
    assert client.get("/dashboard/", follow_redirects=False).status_code == 302


def test_profile_edit_and_url_validation(client, db_session):
    user = _create_user(db_session, email="alice@example.edu", password="GoodPassword1!")
    _login(client, "alice@example.edu", "GoodPassword1!")

    # Reject dangerous javascript: URL
    r_bad = client.post(
        "/profile/edit",
        data={
            "full_name": "Alice Verma",
            "github_url": "javascript:alert(1)",
        },
    )
    assert r_bad.status_code == 200
    assert "http://" in r_bad.get_data(as_text=True)

    # Valid update (email tampering ignored)
    r_ok = client.post(
        "/profile/edit",
        data={
            "full_name": "Alice V.",
            "email": "hacked@example.edu",
            "branch": "AI & DS",
            "semester": "5",
            "bio": "Building Flask apps.",
            "interests": "Web Dev, ML",
            "github_url": "https://github.com/alice-example",
            "linkedin_url": "https://linkedin.com/in/alice-example",
        },
        follow_redirects=True,
    )
    assert r_ok.status_code == 200
    db_session.refresh(user)
    assert user.full_name == "Alice V."
    assert user.email == "alice@example.edu"
    assert user.branch == "AI & DS"
    assert user.semester == 5
    assert user.github_url == "https://github.com/alice-example"


def test_skills_crud_and_case_insensitive_deduplication(client, db_session):
    user = _create_user(db_session, email="alice@example.edu", password="GoodPassword1!")
    db_session.add(Skill(name="Python", category="Programming"))
    db_session.commit()
    _login(client, "alice@example.edu", "GoodPassword1!")

    # Add existing catalog skill with different casing
    r_add = client.post(
        "/profile/skills/add",
        data={"skill_name": "python", "category": "Programming", "proficiency": "Beginner"},
        follow_redirects=True,
    )
    assert r_add.status_code == 200
    assert db_session.scalar(db.select(db.func.count(Skill.id))) == 1

    us = db_session.scalar(db.select(UserSkill).filter_by(user_id=user.id))
    assert us is not None
    assert us.proficiency == "Beginner"

    # Duplicate add prevented gracefully
    r_dup = client.post(
        "/profile/skills/add",
        data={"skill_name": "Python", "category": "Programming", "proficiency": "Advanced"},
        follow_redirects=True,
    )
    assert "already on your profile" in r_dup.get_data(as_text=True)

    # Update proficiency
    r_upd = client.post(
        f"/profile/skills/{us.id}/update",
        data={f"us_{us.id}-proficiency": "Intermediate"},
        follow_redirects=True,
    )
    assert r_upd.status_code == 200
    db_session.refresh(us)
    assert us.proficiency == "Intermediate"

    # Delete skill
    r_del = client.post(f"/profile/skills/{us.id}/delete", follow_redirects=True)
    assert r_del.status_code == 200
    assert db_session.get(UserSkill, us.id) is None


def test_authorization_blocks_modifying_other_users_records(client, db_session):
    alice = _create_user(db_session, email="alice@example.edu", password="GoodPassword1!")
    bob = _create_user(
        db_session, email="bob@example.edu", password="GoodPassword1!", full_name="Bob"
    )
    skill = Skill(name="Flask", category="Web")
    db_session.add(skill)
    db_session.flush()
    bob_skill = UserSkill(user_id=bob.id, skill_id=skill.id, proficiency="Intermediate")
    bob_note = Notification(user_id=bob.id, title="Private", message="Bob only")
    db_session.add_all([bob_skill, bob_note])
    db_session.commit()

    # Log in as Alice and try to alter Bob's skill & notification
    _login(client, "alice@example.edu", "GoodPassword1!")

    assert (
        client.post(
            f"/profile/skills/{bob_skill.id}/update",
            data={f"us_{bob_skill.id}-proficiency": "Advanced"},
        ).status_code
        == 403
    )
    assert client.post(f"/profile/skills/{bob_skill.id}/delete").status_code == 403
    assert client.post(f"/dashboard/notifications/{bob_note.id}/read").status_code == 403

    # Confirm Bob's records remain untouched
    assert db_session.get(UserSkill, bob_skill.id).proficiency == "Intermediate"
    assert db_session.get(Notification, bob_note.id).is_read is False
    assert alice.id != bob.id


def test_dashboard_renders_real_database_records_and_marks_notifications(client, db_session):
    user = _create_user(db_session, email="alice@example.edu", password="GoodPassword1!")
    internship = Internship(
        title="[DEMO] Python Intern",
        company="DemoCorp",
        description="Sample",
        deadline=date.today() + timedelta(days=10),
        is_demo=True,
        is_active=True,
    )
    team = Team(name="HackSquad", description="Demo team", owner_id=user.id, max_members=4)
    event = Event(
        title="[SAMPLE] Hackathon",
        description="Campus event",
        category="Hackathon",
        event_date=datetime.now(timezone.utc) + timedelta(days=12),
        location="Lab 1",
        is_demo=True,
        is_published=True,
    )
    note = Notification(user_id=user.id, title="Deadline Soon", message="Check listing")
    db_session.add_all([internship, team, event, note])
    db_session.flush()
    db_session.add(Application(user_id=user.id, internship_id=internship.id, status="Saved"))
    db_session.add(TeamMember(team_id=team.id, user_id=user.id, role="Owner", status="Accepted"))
    db_session.commit()

    _login(client, "alice@example.edu", "GoodPassword1!")
    resp = client.get("/dashboard/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "[DEMO] Python Intern" in html
    assert "HackSquad" in html
    assert "[SAMPLE] Hackathon" in html
    assert "Deadline Soon" in html
    assert "applicationProgressChart" in html

    # Mark single notification read
    client.post(f"/dashboard/notifications/{note.id}/read", follow_redirects=True)
    db_session.refresh(note)
    assert note.is_read is True


def test_csrf_protection_enabled_rejects_post_without_token():
    csrf_app = create_app("testing")
    csrf_app.config["WTF_CSRF_ENABLED"] = True
    with csrf_app.app_context():
        db.create_all()
        test_client = csrf_app.test_client()
        resp = test_client.post(
            "/auth/login",
            data={"email": "a@example.edu", "password": "Password123!"},
        )
        assert resp.status_code == 400
        assert "Security Check Failed" in resp.get_data(as_text=True)
        db.session.remove()
        db.drop_all()


def test_custom_404_error_page(client):
    resp = client.get("/does-not-exist-anywhere")
    assert resp.status_code == 404
    assert "Page Not Found" in resp.get_data(as_text=True)
