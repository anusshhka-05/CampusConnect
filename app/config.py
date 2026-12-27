"""Application configuration classes for CampusConnect.

Keeping configuration in separate classes (Development, Testing, Production)
makes it easy to run safe defaults locally while enforcing strict security
rules in production.
"""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.exc import ArgumentError
from sqlalchemy.engine import make_url

if os.getenv("FLASK_ENV", "development").strip().lower() != "production":
    load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = BASE_DIR / "instance"

WEAK_SECRET_KEYS = {
    "",
    "replace-with-a-random-secret-key",
    "dev-only-insecure-secret-key-change-me",
    "test-secret-key-not-for-production",
    "changeme",
    "secret",
}


def _get_max_content_length() -> int:
    """Read upload size limit from environment, defaulting to 5 MB."""
    raw_mb = os.getenv("MAX_UPLOAD_MB", "5")
    try:
        mb = int(raw_mb)
    except ValueError:
        mb = 5
    return max(1, mb) * 1024 * 1024


def _get_bool_env(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be set to true or false.")


def _normalize_postgres_url(database_url: str) -> str:
    try:
        url = make_url(database_url)
    except (ArgumentError, TypeError, ValueError) as error:
        raise ValueError("DATABASE_URL is not a valid database URL.") from error

    if url.get_backend_name() != "postgresql":
        raise ValueError("Production DATABASE_URL must use PostgreSQL.")
    if not url.username or not url.host or not url.database:
        raise ValueError(
            "Production DATABASE_URL must include a username, host, and database."
        )
    sslmode = str(url.query.get("sslmode", "")).lower()
    if sslmode not in {"require", "verify-ca", "verify-full"}:
        raise ValueError(
            "Production DATABASE_URL must enable TLS with sslmode=require "
            "or stronger."
        )
    return url.set(drivername="postgresql+psycopg").render_as_string(
        hide_password=False
    )


class BaseConfig:
    """Shared settings inherited by all environments."""

    DEBUG = False
    TESTING = False

    SECRET_KEY = os.getenv("SECRET_KEY")

    # SQLAlchemy settings
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL") or (
        f"sqlite:///{(INSTANCE_DIR / 'campusconnect.db').as_posix()}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Session & cookie security defaults
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    # File upload settings (used in Phase 4)
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER") or str(INSTANCE_DIR / "uploads")
    RESOURCE_UPLOADS_ENABLED = True
    RESOURCE_UPLOADS_PERSISTENT = True
    MAX_CONTENT_LENGTH = _get_max_content_length()
    ALLOWED_EXTENSIONS = {
        "pdf",
        "doc",
        "docx",
        "ppt",
        "pptx",
        "txt",
        "md",
        "png",
        "jpg",
        "jpeg",
        "zip",
    }

    # Gemini AI settings (used in Phase 5 — never sent to the frontend)
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    GEMINI_TIMEOUT_MS = 15_000
    GEMINI_MAX_OUTPUT_TOKENS = 2_048
    AI_MAX_REQUEST_BYTES = 16 * 1024

    # Flask-Limiter uses its free, process-local memory store.
    RATELIMIT_STORAGE_URI = "memory://"
    RATELIMIT_HEADERS_ENABLED = True
    RATELIMIT_ENABLED = True
    RATE_LIMIT_LOGIN = os.getenv("RATE_LIMIT_LOGIN", "5 per minute")
    RATE_LIMIT_REGISTER = os.getenv("RATE_LIMIT_REGISTER", "5 per hour")
    RATE_LIMIT_ASSISTANT = os.getenv("RATE_LIMIT_ASSISTANT", "10 per hour")
    RATE_LIMIT_UPLOAD = os.getenv("RATE_LIMIT_UPLOAD", "5 per hour")
    RATE_LIMIT_TEAM_JOIN = os.getenv("RATE_LIMIT_TEAM_JOIN", "10 per hour")
    RATE_LIMIT_REPORT = os.getenv("RATE_LIMIT_REPORT", "5 per hour")
    RATE_LIMIT_MODERATION = os.getenv("RATE_LIMIT_MODERATION", "30 per hour")

    @staticmethod
    def init_app(app) -> None:
        """Hook for environment-specific startup validation."""


class DevelopmentConfig(BaseConfig):
    """Settings for local development on your laptop."""

    DEBUG = True
    SECRET_KEY = os.getenv("SECRET_KEY") or "dev-only-insecure-secret-key-change-me"
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False

    @staticmethod
    def init_app(app) -> None:
        app.config["RESOURCE_UPLOADS_ENABLED"] = _get_bool_env(
            "RESOURCE_UPLOADS_ENABLED", True
        )
        app.config["RESOURCE_UPLOADS_PERSISTENT"] = _get_bool_env(
            "RESOURCE_UPLOADS_PERSISTENT", True
        )


class TestingConfig(BaseConfig):
    """Isolated settings for automated Pytest runs."""

    TESTING = True
    DEBUG = False
    SECRET_KEY = "test-secret-key-not-for-production"
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL") or "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False
    UPLOAD_FOLDER = str(BASE_DIR / "tests" / "_tmp_uploads")
    RESOURCE_UPLOADS_ENABLED = True
    RESOURCE_UPLOADS_PERSISTENT = True


class ProductionConfig(BaseConfig):
    """Strict settings for deployed environments."""

    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True
    PREFERRED_URL_SCHEME = "https"
    TRUST_PROXY_HEADERS = True
    TRUSTED_HOSTS = [
        host.strip()
        for host in os.getenv("TRUSTED_HOSTS", "").split(",")
        if host.strip()
    ]
    RESOURCE_UPLOADS_ENABLED = False
    RESOURCE_UPLOADS_PERSISTENT = False

    @staticmethod
    def init_app(app) -> None:
        env_secret = os.getenv("SECRET_KEY")
        if env_secret:
            app.config["SECRET_KEY"] = env_secret
        secret = (app.config.get("SECRET_KEY") or "").strip()
        if not secret or secret.lower() in WEAK_SECRET_KEYS:
            raise ValueError(
                "SECRET_KEY environment variable must be set to a strong "
                "value in production."
            )
        if len(secret) < 16:
            raise ValueError(
                "SECRET_KEY must be at least 16 characters long in production."
            )
        trusted_hosts = app.config.get("TRUSTED_HOSTS") or []
        if not trusted_hosts or any(
            not host or host == "*" or "/" in host or any(c.isspace() for c in host)
            for host in trusted_hosts
        ):
            raise ValueError(
                "TRUSTED_HOSTS must list exact production host names."
            )

        uploads_enabled = _get_bool_env("RESOURCE_UPLOADS_ENABLED", False)
        uploads_persistent = _get_bool_env("RESOURCE_UPLOADS_PERSISTENT", False)
        app.config["RESOURCE_UPLOADS_ENABLED"] = uploads_enabled
        app.config["RESOURCE_UPLOADS_PERSISTENT"] = uploads_persistent

        database_url = app.config.get("SQLALCHEMY_DATABASE_URI", "")
        app.config["SQLALCHEMY_DATABASE_URI"] = _normalize_postgres_url(
            database_url
        )
        if app.config["RESOURCE_UPLOADS_ENABLED"] and not app.config[
            "RESOURCE_UPLOADS_PERSISTENT"
        ]:
            raise ValueError(
                "Production uploads require persistent storage. Set "
                "RESOURCE_UPLOADS_PERSISTENT=true only after configuring it."
            )


CONFIG_BY_NAME = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
