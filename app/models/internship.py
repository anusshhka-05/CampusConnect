"""Internship and Application models."""

from __future__ import annotations

from datetime import date, datetime, timezone

from app.extensions import db

APPLICATION_STATUSES = (
    "Saved",
    "Applied",
    "Shortlisted",
    "Interview Scheduled",
    "Selected",
    "Rejected",
)

ACTIVE_APPLICATION_STATUSES = ("Applied", "Shortlisted", "Interview Scheduled")

WORK_MODES = ("Remote", "Hybrid", "On-site")


def _utc_now() -> datetime:
    """Return the current UTC time (timezone-aware)."""
    return datetime.now(timezone.utc)


class Internship(db.Model):
    """Internship opportunity listing (demo listings are clearly flagged)."""

    __tablename__ = "internships"
    __table_args__ = (
        db.CheckConstraint(
            "work_mode IN ('Remote', 'Hybrid', 'On-site')",
            name="ck_internships_work_mode",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False, index=True)
    company = db.Column(db.String(120), nullable=False, index=True)
    location = db.Column(db.String(120), nullable=False, default="Remote")
    work_mode = db.Column(db.String(30), nullable=False, default="Remote")
    stipend = db.Column(db.String(60), nullable=True)
    duration = db.Column(db.String(60), nullable=True)
    description = db.Column(db.Text, nullable=False)
    required_skills = db.Column(db.String(500), nullable=True)
    external_url = db.Column(db.String(500), nullable=True)
    deadline = db.Column(db.Date, nullable=True, index=True)

    # Clearly distinguishes fictional seed listings from real ones
    is_demo = db.Column(db.Boolean, nullable=False, default=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    is_moderated_hidden = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=db.false(),
    )

    created_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )

    applications = db.relationship(
        "Application",
        back_populates="internship",
        cascade="all, delete-orphan",
        lazy="select",
    )

    def skills_list(self) -> list[str]:
        """Return required skills split cleanly as a list."""
        if not self.required_skills:
            return []
        return [s.strip() for s in self.required_skills.split(",") if s.strip()]

    @property
    def is_expired(self) -> bool:
        """Return True when the internship has a deadline strictly in the past."""
        return bool(self.deadline and self.deadline < date.today())

    def __repr__(self) -> str:
        return f"<Internship id={self.id} title={self.title!r} company={self.company!r}>"


class Application(db.Model):
    """Tracks a student's saved or manually applied internship status."""

    __tablename__ = "applications"
    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "internship_id",
            name="uq_user_internship_application",
        ),
        db.CheckConstraint(
            "status IN ('Saved', 'Applied', 'Shortlisted', "
            "'Interview Scheduled', 'Selected', 'Rejected')",
            name="ck_applications_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    internship_id = db.Column(
        db.Integer,
        db.ForeignKey("internships.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status = db.Column(db.String(30), nullable=False, default="Saved", index=True)
    notes = db.Column(db.Text, nullable=True)
    applied_at = db.Column(db.DateTime(timezone=True), nullable=True)
    interview_date = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )

    user = db.relationship("User", back_populates="applications")
    internship = db.relationship("Internship", back_populates="applications")

    @property
    def applied_date(self) -> date | None:
        """Return the calendar date portion of applied_at for date inputs."""
        return self.applied_at.date() if self.applied_at else None

    def __repr__(self) -> str:
        return (
            f"<Application user_id={self.user_id} internship_id={self.internship_id} "
            f"status={self.status!r}>"
        )
