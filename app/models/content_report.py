"""Student-submitted reports and moderator decisions."""

from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db

CONTENT_REPORT_TARGETS = ("team", "resource", "internship", "event")
CONTENT_REPORT_REASONS = (
    "Spam",
    "Inappropriate content",
    "Misleading information",
    "Copyright concern",
    "Other",
)
CONTENT_REPORT_STATUSES = ("Pending", "Resolved", "Dismissed")
CONTENT_REPORT_ACTIONS = ("Hidden", "Restored")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ContentReport(db.Model):
    """One student's report about one supported public content record."""

    __tablename__ = "content_reports"
    __table_args__ = (
        db.CheckConstraint(
            "target_type IN ('team', 'resource', 'internship', 'event')",
            name="ck_content_reports_target_type",
        ),
        db.CheckConstraint("target_id > 0", name="ck_content_reports_target_id"),
        db.CheckConstraint(
            "reason IN ('Spam', 'Inappropriate content', 'Misleading information', "
            "'Copyright concern', 'Other')",
            name="ck_content_reports_reason",
        ),
        db.CheckConstraint(
            "details IS NULL OR length(details) <= 1000",
            name="ck_content_reports_details_length",
        ),
        db.CheckConstraint(
            "reviewer_note IS NULL OR length(reviewer_note) <= 1000",
            name="ck_content_reports_reviewer_note_length",
        ),
        db.CheckConstraint(
            "status IN ('Pending', 'Resolved', 'Dismissed')",
            name="ck_content_reports_status",
        ),
        db.CheckConstraint(
            "moderation_action IS NULL OR moderation_action IN ('Hidden', 'Restored')",
            name="ck_content_reports_action",
        ),
        db.UniqueConstraint(
            "reporter_id",
            "target_type",
            "target_id",
            name="uq_content_reports_reporter_target",
        ),
        db.Index("ix_content_reports_status_created", "status", "created_at"),
        db.Index("ix_content_reports_target", "target_type", "target_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    target_type = db.Column(db.String(20), nullable=False)
    target_id = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(40), nullable=False)
    details = db.Column(db.String(1000), nullable=True)
    status = db.Column(
        db.String(20),
        nullable=False,
        default="Pending",
        server_default="Pending",
        index=True,
    )
    reviewer_note = db.Column(db.String(1000), nullable=True)
    moderation_action = db.Column(db.String(20), nullable=True)
    reviewed_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utc_now)
    reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    reporter = db.relationship(
        "User",
        foreign_keys=[reporter_id],
        back_populates="submitted_reports",
    )
    reviewer = db.relationship(
        "User",
        foreign_keys=[reviewed_by_id],
        back_populates="reviewed_reports",
    )

    def __repr__(self) -> str:
        return (
            f"<ContentReport id={self.id} target={self.target_type}:{self.target_id} "
            f"status={self.status!r}>"
        )
