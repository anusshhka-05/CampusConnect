"""College Event model."""

from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db

EVENT_CATEGORIES = ("Workshop", "Hackathon", "Seminar", "Cultural", "Technical", "Other")


def _utc_now() -> datetime:
    """Return the current UTC time (timezone-aware)."""
    return datetime.now(timezone.utc)


class Event(db.Model):
    """College event listing (sample events are clearly flagged)."""

    __tablename__ = "events"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False, default="Technical", index=True)
    event_date = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    location = db.Column(db.String(150), nullable=False)
    organizer = db.Column(db.String(120), nullable=True)
    registration_url = db.Column(db.String(500), nullable=True)

    is_demo = db.Column(db.Boolean, nullable=False, default=True)
    is_published = db.Column(db.Boolean, nullable=False, default=True)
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

    created_by = db.relationship("User", back_populates="events_created")

    def __repr__(self) -> str:
        return f"<Event id={self.id} title={self.title!r} category={self.category!r}>"
