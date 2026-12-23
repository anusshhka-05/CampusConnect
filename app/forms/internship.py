"""Forms for application tracking and admin internship management."""

from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Length, Optional, ValidationError

from app.forms import make_choices
from app.models.internship import APPLICATION_STATUSES, WORK_MODES
from app.utils.validators import is_safe_http_url

STATUS_CHOICES = make_choices([(status, status) for status in APPLICATION_STATUSES])
WORK_MODE_CHOICES = make_choices([(mode, mode) for mode in WORK_MODES])


def _check_safe_url(_form, field) -> None:
    if field.data and not is_safe_http_url(field.data):
        raise ValidationError("Enter a valid URL starting with http:// or https://")


class ApplicationUpdateForm(FlaskForm):
    """Student form to update an application's status, dates, and notes."""

    status = SelectField(
        "Application Status",
        choices=STATUS_CHOICES,
        validators=[DataRequired(message="Please select a status.")],
    )
    applied_date = DateField(
        "Date Applied",
        format="%Y-%m-%d",
        validators=[Optional()],
    )
    interview_date = DateField(
        "Interview Date",
        format="%Y-%m-%d",
        validators=[Optional()],
    )
    notes = TextAreaField(
        "Personal Notes",
        validators=[Optional(), Length(max=2000)],
        render_kw={
            "rows": 4,
            "placeholder": "e.g., Recruiter name, topics to revise, resume version used...",
        },
    )
    submit = SubmitField("Save Tracking Update")


class InternshipForm(FlaskForm):
    """Admin form to create or edit an internship listing."""

    title = StringField(
        "Internship Title",
        validators=[
            DataRequired(message="Title is required."),
            Length(min=3, max=150, message="Title must be 3 to 150 characters."),
        ],
        render_kw={"placeholder": "e.g., Backend Python Intern"},
    )
    company = StringField(
        "Company Name",
        validators=[
            DataRequired(message="Company name is required."),
            Length(min=2, max=120, message="Company must be 2 to 120 characters."),
        ],
        render_kw={"placeholder": "e.g., Asterisk Labs"},
    )
    location = StringField(
        "Location",
        validators=[
            DataRequired(message="Location is required."),
            Length(min=2, max=120),
        ],
        render_kw={"placeholder": "e.g., Remote, Bengaluru, Pune"},
    )
    work_mode = SelectField(
        "Work Mode",
        choices=WORK_MODE_CHOICES,
        default="Remote",
        validators=[DataRequired()],
    )
    stipend = StringField(
        "Stipend",
        validators=[Optional(), Length(max=60)],
        render_kw={"placeholder": "e.g., ₹12,000 / month or Unpaid"},
    )
    duration = StringField(
        "Duration",
        validators=[Optional(), Length(max=60)],
        render_kw={"placeholder": "e.g., 2 months, 6 months"},
    )
    required_skills = StringField(
        "Required Skills (comma-separated)",
        validators=[Optional(), Length(max=500)],
        render_kw={"placeholder": "e.g., Python, Flask, SQL, Git"},
    )
    deadline = DateField(
        "Application Deadline",
        format="%Y-%m-%d",
        validators=[Optional()],
    )
    external_url = StringField(
        "External Application URL",
        validators=[Optional(), Length(max=500), _check_safe_url],
        render_kw={"placeholder": "https://company.example.com/apply"},
    )
    description = TextAreaField(
        "Description",
        validators=[
            DataRequired(message="Description is required."),
            Length(min=10, max=4000, message="Description must be at least 10 characters."),
        ],
        render_kw={"rows": 5, "placeholder": "Describe responsibilities, learning goals, and eligibility..."},
    )
    is_demo = BooleanField("Mark as fictional DEMO listing", default=False)
    is_active = BooleanField("Active (visible to students)", default=True)
    submit = SubmitField("Save Listing")
