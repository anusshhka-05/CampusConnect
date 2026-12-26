"""User, Skill, and UserSkill models."""

from __future__ import annotations

from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


def _utc_now() -> datetime:
    """Return the current UTC time (timezone-aware)."""
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    """Registered student or administrator account."""

    __tablename__ = "users"
    __table_args__ = (
        db.CheckConstraint("role IN ('student', 'admin')", name="ck_users_role"),
        db.CheckConstraint(
            "semester IS NULL OR (semester >= 1 AND semester <= 8)",
            name="ck_users_semester",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")

    # Student profile details
    branch = db.Column(db.String(100), nullable=True)
    semester = db.Column(db.Integer, nullable=True)
    bio = db.Column(db.Text, nullable=True)
    interests = db.Column(db.String(500), nullable=True)
    github_url = db.Column(db.String(255), nullable=True)
    linkedin_url = db.Column(db.String(255), nullable=True)

    is_active_account = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )

    # Relationships
    user_skills = db.relationship(
        "UserSkill",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="select",
    )
    applications = db.relationship(
        "Application",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="select",
    )
    created_teams = db.relationship(
        "Team",
        back_populates="owner",
        cascade="all, delete-orphan",
        lazy="select",
    )
    team_memberships = db.relationship(
        "TeamMember",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="select",
    )
    resources = db.relationship(
        "Resource",
        back_populates="uploader",
        lazy="select",
    )
    events_created = db.relationship(
        "Event",
        back_populates="created_by",
        lazy="select",
    )
    notifications = db.relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="select",
    )
    submitted_reports = db.relationship(
        "ContentReport",
        foreign_keys="ContentReport.reporter_id",
        back_populates="reporter",
        lazy="select",
    )
    reviewed_reports = db.relationship(
        "ContentReport",
        foreign_keys="ContentReport.reviewed_by_id",
        back_populates="reviewer",
        lazy="select",
    )

    def set_password(self, raw_password: str) -> None:
        """Hash and store a plain-text password using Werkzeug."""
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verify a plain-text password against the stored hash."""
        return check_password_hash(self.password_hash, raw_password)

    @property
    def is_admin(self) -> bool:
        """Return True if this user holds the admin role."""
        return self.role == "admin"

    @property
    def is_active(self) -> bool:  # type: ignore[override]
        """Used by Flask-Login to block disabled accounts."""
        return self.is_active_account

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r} role={self.role!r}>"


class Skill(db.Model):
    """Canonical catalog of technical and soft skills."""

    __tablename__ = "skills"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), unique=True, nullable=False, index=True)
    category = db.Column(db.String(50), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)

    user_skills = db.relationship(
        "UserSkill",
        back_populates="skill",
        cascade="all, delete-orphan",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<Skill id={self.id} name={self.name!r}>"


class UserSkill(db.Model):
    """Join table linking a User to a Skill with a proficiency level."""

    __tablename__ = "user_skills"
    __table_args__ = (
        db.UniqueConstraint("user_id", "skill_id", name="uq_user_skill"),
        db.CheckConstraint(
            "proficiency IN ('Beginner', 'Intermediate', 'Advanced')",
            name="ck_user_skills_proficiency",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    skill_id = db.Column(
        db.Integer,
        db.ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    proficiency = db.Column(db.String(20), nullable=False, default="Beginner")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)

    user = db.relationship("User", back_populates="user_skills")
    skill = db.relationship("Skill", back_populates="user_skills")

    def __repr__(self) -> str:
        return (
            f"<UserSkill user_id={self.user_id} skill_id={self.skill_id} "
            f"proficiency={self.proficiency!r}>"
        )
