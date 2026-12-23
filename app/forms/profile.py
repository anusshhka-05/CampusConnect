"""Student profile and skill management forms."""

from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional, ValidationError

from app.forms import make_choices
from app.utils.validators import is_safe_http_url

PROFICIENCY_CHOICES = make_choices(
    [
        ("Beginner", "Beginner"),
        ("Intermediate", "Intermediate"),
        ("Advanced", "Advanced"),
    ]
)

SEMESTER_CHOICES = make_choices(
    [("", "Not specified")] + [(str(n), f"Semester {n}") for n in range(1, 9)]
)

SKILL_CATEGORY_CHOICES = make_choices(
    [
        ("Programming", "Programming"),
        ("Web", "Web"),
        ("Data", "Data"),
        ("Cloud", "Cloud"),
        ("Design", "Design"),
        ("Tools", "Tools"),
        ("Core CS", "Core CS"),
        ("Soft Skills", "Soft Skills"),
        ("Other", "Other"),
    ]
)


def _check_safe_url(_form, field) -> None:
    if field.data and not is_safe_http_url(field.data):
        raise ValidationError("Enter a valid URL starting with http:// or https://")


class ProfileForm(FlaskForm):
    """Edit form for a logged-in student's profile details."""

    full_name = StringField(
        "Full Name",
        validators=[
            DataRequired(message="Full name is required."),
            Length(min=2, max=120, message="Name must be 2 to 120 characters."),
        ],
    )
    branch = StringField(
        "Branch / Department",
        validators=[Optional(), Length(max=100)],
        render_kw={"placeholder": "e.g., Computer Science"},
    )
    semester = SelectField(
        "Semester",
        choices=SEMESTER_CHOICES,
        validators=[Optional()],
    )
    bio = TextAreaField(
        "Short Bio",
        validators=[Optional(), Length(max=1000)],
        render_kw={
            "rows": 3,
            "placeholder": "Share what you're learning, building, or looking for...",
        },
    )
    interests = StringField(
        "Interests",
        validators=[Optional(), Length(max=500)],
        render_kw={"placeholder": "e.g., Web Development, AI, Open Source"},
    )
    github_url = StringField(
        "GitHub URL",
        validators=[Optional(), Length(max=255), _check_safe_url],
        render_kw={"placeholder": "https://github.com/your-username"},
    )
    linkedin_url = StringField(
        "LinkedIn URL",
        validators=[Optional(), Length(max=255), _check_safe_url],
        render_kw={"placeholder": "https://linkedin.com/in/your-profile"},
    )
    submit = SubmitField("Save Profile Changes")

    def validate_semester(self, field) -> None:
        if field.data:
            try:
                value = int(field.data)
            except ValueError as exc:
                raise ValidationError("Choose a valid semester (1–8).") from exc
            if not 1 <= value <= 8:
                raise ValidationError("Semester must be between 1 and 8.")


class AddSkillForm(FlaskForm):
    """Add a skill to the logged-in student's profile."""

    skill_name = StringField(
        "Skill Name",
        validators=[
            DataRequired(message="Please enter a skill name."),
            Length(min=1, max=60, message="Skill name must be 1 to 60 characters."),
        ],
        render_kw={"placeholder": "e.g., Python, React, SQL", "list": "skill-suggestions"},
    )
    category = SelectField(
        "Category",
        choices=SKILL_CATEGORY_CHOICES,
        default="Programming",
        validators=[DataRequired()],
    )
    proficiency = SelectField(
        "Proficiency",
        choices=PROFICIENCY_CHOICES,
        default="Beginner",
        validators=[DataRequired()],
    )
    submit = SubmitField("Add Skill")


class UpdateSkillForm(FlaskForm):
    """Update the proficiency level of an existing profile skill."""

    proficiency = SelectField(
        "Proficiency",
        choices=PROFICIENCY_CHOICES,
        validators=[DataRequired()],
    )
    submit = SubmitField("Update")
