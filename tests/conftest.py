"""Shared Pytest fixtures for CampusConnect."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app import create_app
from app.extensions import db


@pytest.fixture()
def app():
    """Create a fresh Flask app backed by an in-memory SQLite database."""
    test_app = create_app("testing")
    with test_app.app_context():
        db.create_all()
        yield test_app
        db.session.remove()
        db.drop_all()

    # Clean up temporary upload directory created during testing
    upload_dir = Path(test_app.config["UPLOAD_FOLDER"])
    if upload_dir.exists():
        shutil.rmtree(upload_dir, ignore_errors=True)


@pytest.fixture()
def client(app):
    """Return a Flask test client for making HTTP requests."""
    return app.test_client()


@pytest.fixture()
def db_session(app):
    """Expose the SQLAlchemy session inside an active app context."""
    return db.session
