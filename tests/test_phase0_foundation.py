"""Phase 0 tests: application factory, database schema, constraints, and health checks."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.extensions import db
from app.models import (
    Application,
    Event,
    Internship,
    Notification,
    Resource,
    Skill,
    Team,
    TeamMember,
    User,
    UserSkill,
)


EXPECTED_TABLES = {
    "users",
    "skills",
    "user_skills",
    "internships",
    "applications",
    "teams",
    "team_members",
    "resources",
    "events",
    "notifications",
}


def test_app_factory_creates_testing_app(app):
    assert app.config["TESTING"] is True
    assert app.config["DEBUG"] is False
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"


def test_production_config_requires_strong_secret_key(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    # BaseConfig.SECRET_KEY was evaluated at import time; test the validator directly
    from app.config import ProductionConfig

    class DummyApp:
        config = {"SECRET_KEY": ""}

    with pytest.raises(ValueError, match="SECRET_KEY"):
        ProductionConfig.init_app(DummyApp())

    class ShortKeyApp:
        config = {"SECRET_KEY": "too-short"}

    with pytest.raises(ValueError, match="16 characters"):
        ProductionConfig.init_app(ShortKeyApp())

    for weak in (
        "replace-with-a-random-secret-key",
        "dev-only-insecure-secret-key-change-me",
        "test-secret-key-not-for-production",
    ):
        class WeakKeyApp:
            config = {"SECRET_KEY": weak}

        with pytest.raises(ValueError, match="SECRET_KEY"):
            ProductionConfig.init_app(WeakKeyApp())


def test_seed_script_blocked_in_production(monkeypatch):
    from scripts.seed_db import seed_database

    monkeypatch.setenv("FLASK_ENV", "production")
    with pytest.raises(RuntimeError, match="production"):
        seed_database("production")

    # Even when no explicit argument is passed, FLASK_ENV=production must block it
    with pytest.raises(RuntimeError, match="production"):
        seed_database()


def test_invalid_config_name_raises_value_error():
    with pytest.raises(ValueError, match="Unknown configuration name"):
        create_app("nonexistent_env")


def test_all_expected_tables_exist(app):
    tables = set(inspect(db.engine).get_table_names())
    assert EXPECTED_TABLES.issubset(tables)


def test_sqlite_foreign_keys_are_enabled(app):
    result = db.session.execute(text("PRAGMA foreign_keys")).scalar()
    assert result == 1


def test_health_endpoint_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["status"] == "ok"
    assert payload["app"] == "CampusConnect"
    assert payload["database"] == "connected"
    assert payload["phase"] == 3


def test_root_page_renders_homepage(client):
    response = client.get("/")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "CampusConnect" in body
    assert "Create Student Account" in body


def test_user_password_hashing(db_session):
    user = User(full_name="Test Student", email="student@example.edu")
    user.set_password("StrongPass123!")
    db_session.add(user)
    db_session.commit()

    assert user.password_hash != "StrongPass123!"
    assert user.check_password("StrongPass123!") is True
    assert user.check_password("WrongPassword") is False
    assert user.role == "student"
    assert user.is_admin is False


def test_duplicate_user_email_rejected(db_session):
    u1 = User(full_name="First", email="dup@example.edu")
    u1.set_password("Pass12345!")
    u2 = User(full_name="Second", email="dup@example.edu")
    u2.set_password("Pass12345!")
    db_session.add_all([u1, u2])

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_duplicate_application_prevented(db_session):
    user = User(full_name="Applicant", email="apply@example.edu")
    user.set_password("Pass12345!")
    internship = Internship(
        title="[DEMO] Test Role",
        company="Demo Corp",
        description="Fictional test listing.",
        is_demo=True,
    )
    db_session.add_all([user, internship])
    db_session.flush()

    app1 = Application(user_id=user.id, internship_id=internship.id, status="Saved")
    app2 = Application(user_id=user.id, internship_id=internship.id, status="Applied")
    db_session.add_all([app1, app2])

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_duplicate_team_membership_prevented(db_session):
    owner = User(full_name="Owner", email="owner@example.edu")
    owner.set_password("Pass12345!")
    member = User(full_name="Member", email="member@example.edu")
    member.set_password("Pass12345!")
    db_session.add_all([owner, member])
    db_session.flush()

    team = Team(
        name="Hack Team",
        description="Building a demo app",
        owner_id=owner.id,
        max_members=4,
    )
    db_session.add(team)
    db_session.flush()

    m1 = TeamMember(team_id=team.id, user_id=member.id, status="Pending")
    m2 = TeamMember(team_id=team.id, user_id=member.id, status="Accepted")
    db_session.add_all([m1, m2])

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_user_skill_uniqueness_and_core_models(db_session):
    user = User(full_name="Skill User", email="skill@example.edu", semester=4)
    user.set_password("Pass12345!")
    skill = Skill(name="Python", category="Programming")
    db_session.add_all([user, skill])
    db_session.flush()

    db_session.add(UserSkill(user_id=user.id, skill_id=skill.id, proficiency="Intermediate"))
    db_session.add(
        Resource(
            title="Unit 1 Notes",
            subject="DBMS",
            semester=4,
            original_filename="dbms_unit1.pdf",
            stored_filename="uuid-sample-001.pdf",
            file_size=1024,
            file_type="pdf",
            uploader_id=user.id,
        )
    )
    db_session.add(
        Event(
            title="[SAMPLE] Tech Talk",
            description="Sample event description",
            category="Seminar",
            event_date=datetime.now(timezone.utc),
            location="Room 101",
            is_demo=True,
        )
    )
    db_session.add(
        Notification(
            user_id=user.id,
            title="Welcome",
            message="Hello CampusConnect!",
            category="info",
        )
    )
    db_session.commit()

    # Adding duplicate (user_id, skill_id) must fail
    db_session.add(UserSkill(user_id=user.id, skill_id=skill.id, proficiency="Beginner"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
