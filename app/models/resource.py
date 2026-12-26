"""Academic study Resource model."""

from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db

RESOURCE_REVIEW_STATUSES = ("Pending", "Approved", "Rejected")


def _utc_now() -> datetime:
    """Return the current UTC time (timezone-aware)."""
    return datetime.now(timezone.utc)


class Resource(db.Model):
    """Uploaded study note, slide deck, lab manual, or reference file."""

    __tablename__ = "resources"
    __table_args__ = (
        db.CheckConstraint(
            "semester >= 1 AND semester <= 8",
            name="ck_resources_semester",
        ),
        db.CheckConstraint("file_size >= 0", name="ck_resources_file_size"),
        db.CheckConstraint(
            "review_status IN ('Pending', 'Approved', 'Rejected')",
            name="ck_resources_review_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    subject = db.Column(db.String(100), nullable=False, index=True)
    semester = db.Column(db.Integer, nullable=False, index=True)

    # Safe filename storage: keep original name for display, UUID name on disk
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), unique=True, nullable=False)
    file_size = db.Column(db.Integer, nullable=False)
    file_type = db.Column(db.String(20), nullable=False)

    uploader_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    review_status = db.Column(
        db.String(20),
        nullable=False,
        default="Pending",
        server_default="Pending",
        index=True,
    )
    is_approved = db.Column(db.Boolean, nullable=False, default=False)
    is_moderated_hidden = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=db.false(),
    )
    download_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)

    uploader = db.relationship("User", back_populates="resources")

    def __repr__(self) -> str:
        return f"<Resource id={self.id} title={self.title!r} subject={self.subject!r}>"
