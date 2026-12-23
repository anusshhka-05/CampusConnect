"""User Notification model."""

from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db


def _utc_now() -> datetime:
    """Return the current UTC time (timezone-aware)."""
    return datetime.now(timezone.utc)


class Notification(db.Model):
    """In-app notification shown on a student's dashboard."""

    __tablename__ = "notifications"
    __table_args__ = (
        db.CheckConstraint(
            "category IN ('info', 'deadline', 'team', 'event', 'system')",
            name="ck_notifications_category",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(120), nullable=False)
    message = db.Column(db.String(400), nullable=False)
    category = db.Column(db.String(30), nullable=False, default="info")
    link = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)

    user = db.relationship("User", back_populates="notifications")

    def __repr__(self) -> str:
        return (
            f"<Notification id={self.id} user_id={self.user_id} "
            f"is_read={self.is_read}>"
        )
