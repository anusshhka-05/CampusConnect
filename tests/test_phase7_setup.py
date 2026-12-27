"""Phase 7 tests for production configuration and operational safeguards."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import pytest
import yaml
from flask import Flask

from app import create_app
from app.config import ProductionConfig, _normalize_postgres_url
from app.models import User
from app.services.admin_provisioning import create_first_admin


def _production_config(monkeypatch, **overrides):
    app = Flask(__name__)
    app.config.from_object(ProductionConfig)
    app.config.update(
        SECRET_KEY="a-production-secret-key-that-is-long-enough",
        TRUSTED_HOSTS=["campusconnect.onrender.com"],
        SQLALCHEMY_DATABASE_URI=(
            "postgresql://campus_user:private-test-value@db.example.test/"
            "campusconnect?sslmode=require"
        ),
        RESOURCE_UPLOADS_ENABLED=False,
        RESOURCE_UPLOADS_PERSISTENT=False,
    )
    app.config.update(overrides)
    monkeypatch.setenv("SECRET_KEY", app.config["SECRET_KEY"])
    return app


def test_postgresql_url_uses_psycopg_and_preserves_tls_parameter():
    url = _normalize_postgres_url(
        "postgresql://app-user:password@db.example.test/app?sslmode=require"
    )
    assert url.startswith("postgresql+psycopg://")
    assert "sslmode=require" in url
    assert "password" in url


@pytest.mark.parametrize(
    "database_url",
    [
        "sqlite:///local.db",
        "postgresql://app:pass@db.example.test/app",
        "postgresql://app:pass@db.example.test/app?sslmode=disable",
        "postgresql://app:pass/app?sslmode=require",
    ],
)
def test_postgresql_url_rejects_sqlite_or_missing_tls(database_url):
    with pytest.raises(ValueError):
        _normalize_postgres_url(database_url)


def test_production_config_normalizes_database_url(monkeypatch):
    app = _production_config(monkeypatch)
    ProductionConfig.init_app(app)
    assert app.config["SQLALCHEMY_DATABASE_URI"].startswith(
        "postgresql+psycopg://"
    )
    assert app.config["SESSION_COOKIE_SECURE"] is True
    assert app.config["REMEMBER_COOKIE_SECURE"] is True
    assert app.config["PREFERRED_URL_SCHEME"] == "https"


def test_production_config_requires_trusted_hosts(monkeypatch):
    app = _production_config(monkeypatch, TRUSTED_HOSTS=[])
    with pytest.raises(ValueError, match="TRUSTED_HOSTS"):
        ProductionConfig.init_app(app)


def test_production_config_rejects_wildcard_trusted_host(monkeypatch):
    app = _production_config(monkeypatch, TRUSTED_HOSTS=["*"])
    with pytest.raises(ValueError, match="exact production host names"):
        ProductionConfig.init_app(app)


def test_production_config_rejects_weak_secret(monkeypatch):
    app = _production_config(monkeypatch, SECRET_KEY="secret")
    with pytest.raises(ValueError, match="strong"):
        ProductionConfig.init_app(app)


def test_production_proxy_applies_https_security_headers(monkeypatch):
    monkeypatch.setenv("FLASK_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "a-production-secret-key-that-is-long-enough")
    monkeypatch.setenv("RESOURCE_UPLOADS_ENABLED", "false")
    monkeypatch.setenv("RESOURCE_UPLOADS_PERSISTENT", "false")
    monkeypatch.setattr(ProductionConfig, "TRUSTED_HOSTS", ["localhost"])
    monkeypatch.setattr(
        ProductionConfig,
        "SQLALCHEMY_DATABASE_URI",
        "postgresql://test:password@db.example.test/app?sslmode=require",
    )

    app = create_app("production")
    response = app.test_client().get(
        "/auth/login",
        headers={
            "X-Forwarded-Proto": "https",
            "X-Forwarded-Host": "localhost",
        },
    )
    assert response.status_code == 200
    assert response.headers["Strict-Transport-Security"].startswith("max-age=")


def test_production_config_disables_uploads_without_persistent_storage(
    monkeypatch,
):
    monkeypatch.delenv("RESOURCE_UPLOADS_ENABLED", raising=False)
    monkeypatch.delenv("RESOURCE_UPLOADS_PERSISTENT", raising=False)
    app = _production_config(monkeypatch)
    ProductionConfig.init_app(app)
    assert app.config["RESOURCE_UPLOADS_ENABLED"] is False


def test_production_config_rejects_nonpersistent_hosted_uploads(monkeypatch):
    monkeypatch.setenv("RESOURCE_UPLOADS_ENABLED", "true")
    monkeypatch.setenv("RESOURCE_UPLOADS_PERSISTENT", "false")
    app = _production_config(monkeypatch)
    with pytest.raises(ValueError, match="persistent storage"):
        ProductionConfig.init_app(app)


def test_production_config_accepts_explicit_persistent_uploads(monkeypatch):
    monkeypatch.setenv("RESOURCE_UPLOADS_ENABLED", "true")
    monkeypatch.setenv("RESOURCE_UPLOADS_PERSISTENT", "true")
    app = _production_config(monkeypatch)
    ProductionConfig.init_app(app)
    assert app.config["RESOURCE_UPLOADS_ENABLED"] is True


def test_resource_upload_endpoint_is_hidden_when_disabled(app, client):
    app.config["RESOURCE_UPLOADS_ENABLED"] = False
    student = User(
        full_name="Upload Disabled Student",
        email="uploads-disabled@example.edu",
        role="student",
    )
    student.set_password("StudentTesting123!")
    from app.extensions import db

    db.session.add(student)
    db.session.commit()
    client.post(
        "/auth/login",
        data={"email": student.email, "password": "StudentTesting123!"},
    )

    response = client.get("/resources/upload")
    assert response.status_code == 404
    library = client.get("/resources/")
    assert b"Upload Resource" not in library.data


def test_first_admin_is_created_once_and_password_is_hashed(db_session):
    admin = create_first_admin(
        "  FIRST.ADMIN@example.edu ",
        "First Admin",
        "a-unique-long-admin-password",
    )
    assert admin.email == "first.admin@example.edu"
    assert admin.is_admin
    assert admin.check_password("a-unique-long-admin-password")
    assert admin.password_hash != "a-unique-long-admin-password"

    with pytest.raises(ValueError, match="already exists"):
        create_first_admin(
            "second.admin@example.edu",
            "Second Admin",
            "another-unique-admin-password",
        )


def test_first_admin_rejects_existing_account_without_promoting_it(db_session):
    student = User(
        full_name="Existing Student",
        email="existing-student@example.edu",
        role="student",
    )
    student.set_password("StudentTesting123!")
    db_session.add(student)
    db_session.commit()

    with pytest.raises(ValueError, match="already belongs"):
        create_first_admin(
            student.email,
            "Would-be Admin",
            "a-unique-long-admin-password",
        )
    db_session.refresh(student)
    assert student.role == "student"


def test_first_admin_rejects_weak_password(db_session):
    with pytest.raises(ValueError, match="at least 16"):
        create_first_admin("admin@example.edu", "Admin", "short")


def test_create_admin_cli_refuses_nonproduction_environment():
    root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env.pop("FLASK_ENV", None)
    result = subprocess.run(
        [
            sys.executable,
            str(root / "scripts" / "create_admin.py"),
            "--email",
            "admin@example.edu",
            "--name",
            "Portfolio Admin",
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert result.returncode == 2
    assert "FLASK_ENV=production" in result.stderr


def test_render_blueprint_uses_free_plan_and_external_database():
    root = Path(__file__).resolve().parents[1]
    blueprint = yaml.safe_load((root / "render.yaml").read_text(encoding="utf-8"))
    assert len(blueprint["services"]) == 1
    web_service = blueprint["services"][0]
    assert web_service["type"] == "web"
    assert web_service["plan"] == "free"
    assert web_service["healthCheckPath"] == "/health"
    assert "gunicorn" in web_service["startCommand"]
    env_vars = {item["key"]: item for item in web_service["envVars"]}
    assert env_vars["SECRET_KEY"]["generateValue"] is True
    assert env_vars["DATABASE_URL"]["sync"] is False
    assert env_vars["TRUSTED_HOSTS"]["value"] == "campusconnect-rvs0.onrender.com"
    assert env_vars["RESOURCE_UPLOADS_ENABLED"]["value"] == "false"
    assert env_vars["RESOURCE_UPLOADS_PERSISTENT"]["value"] == "false"
    assert not any(item["type"] == "postgres" for item in blueprint["services"])


def test_ci_workflow_includes_linux_wsgi_and_postgresql_migration_jobs():
    root = Path(__file__).resolve().parents[1]
    workflow = yaml.safe_load(
        (root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    )
    jobs = workflow["jobs"]
    assert "Gunicorn startup and health response" in str(jobs["test"]["steps"])
    postgres_job = jobs["postgres-migrations"]
    assert postgres_job["services"]["postgres"]["image"].startswith("postgres:")
    assert any(
        "migration twice" in step.get("name", "").lower()
        for step in postgres_job["steps"]
    )
