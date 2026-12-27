"""PostgreSQL migration and model smoke tests for the CI service database."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
from flask_migrate import upgrade
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.extensions import db
from app.models import User
from app.services.admin_provisioning import create_first_admin


@pytest.fixture(scope="module")
def postgres_app():
    if not os.getenv("TEST_DATABASE_URL"):
        pytest.skip("TEST_DATABASE_URL is not configured.")

    app = create_app("testing")
    with app.app_context():
        if db.engine.dialect.name != "postgresql":
            pytest.skip("The isolated migration suite requires PostgreSQL.")
        upgrade(revision="head")
        yield app
        db.session.remove()


def test_postgresql_baseline_upgrade_is_idempotent(postgres_app):
    with postgres_app.app_context():
        upgrade(revision="head")
        upgrade(revision="head")
        tables = set(inspect(db.engine).get_table_names())
        assert {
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
            "content_reports",
            "alembic_version",
        } <= tables
        assert db.session.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one() == "51cf50010ffa"


def test_postgresql_constraints_and_first_admin_work(postgres_app):
    with postgres_app.app_context():
        email = f"phase7-{uuid4().hex}@example.edu"
        admin = create_first_admin(
            email,
            "Temporary CI Administrator",
            "a-ci-only-unique-password-123",
        )
        assert admin.is_admin
        assert admin.check_password("a-ci-only-unique-password-123")

        invalid_user = User(
            full_name="Invalid Role",
            email=f"invalid-{uuid4().hex}@example.edu",
            password_hash="not-a-real-password-hash",
            role="superuser",
        )
        db.session.add(invalid_user)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

        db.session.delete(db.session.get(User, admin.id))
        db.session.commit()
        assert db.session.scalar(
            db.select(User.id).filter_by(email=email)
        ) is None
