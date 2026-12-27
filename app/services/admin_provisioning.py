"""One-time production administrator provisioning."""

from __future__ import annotations

from sqlalchemy import text

from app.extensions import db
from app.models import User
from app.utils.validators import is_valid_email, normalize_email


def create_first_admin(email: str, full_name: str, password: str) -> User:
    """Create the first administrator without promoting an existing account."""
    normalized_email = normalize_email(email)
    name = (full_name or "").strip()
    if not is_valid_email(normalized_email):
        raise ValueError("Enter a valid administrator email address.")
    if not name or len(name) > 120:
        raise ValueError("Administrator name must be between 1 and 120 characters.")
    if len(password) < 16:
        raise ValueError("Administrator password must be at least 16 characters.")
    if db.engine.dialect.name == "postgresql":
        db.session.execute(text("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE"))
    if db.session.scalar(db.select(User.id).filter_by(role="admin")) is not None:
        raise ValueError("An administrator already exists; no account was created.")
    if db.session.scalar(
        db.select(User.id).filter_by(email=normalized_email)
    ) is not None:
        raise ValueError("That email address already belongs to an account.")

    admin = User(
        full_name=name,
        email=normalized_email,
        role="admin",
    )
    admin.set_password(password)
    db.session.add(admin)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return admin
