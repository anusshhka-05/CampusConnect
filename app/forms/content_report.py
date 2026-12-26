"""Validation for student reports and moderator review actions."""

from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import SelectField, SubmitField, TextAreaField
from wtforms.validators import InputRequired, Length, Optional

from app.forms import make_choices
from app.models.content_report import CONTENT_REPORT_REASONS


class ContentReportForm(FlaskForm):
    """A bounded report reason and optional explanation."""

    reason = SelectField(
        "Reason for reporting",
        choices=make_choices(
            [("", "Choose a reason")]
            + [(reason, reason) for reason in CONTENT_REPORT_REASONS]
        ),
        validators=[InputRequired()],
    )
    details = TextAreaField(
        "Additional details (optional)",
        validators=[
            Optional(),
            Length(max=1000, message="Details must be no more than 1000 characters."),
        ],
        render_kw={"rows": 3, "maxlength": 1000},
    )
    submit = SubmitField("Submit Report")


class ReportReviewForm(FlaskForm):
    """A moderator decision with an optional private note."""

    action = SelectField("Moderation action", validators=[InputRequired()])
    reviewer_note = TextAreaField(
        "Private moderator note (optional)",
        validators=[
            Optional(),
            Length(
                max=1000,
                message="Moderator note must be no more than 1000 characters.",
            ),
        ],
        render_kw={"rows": 3, "maxlength": 1000},
    )
    submit = SubmitField("Save Decision")
