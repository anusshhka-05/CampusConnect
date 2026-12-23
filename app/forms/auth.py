"""Authentication forms: student registration and login."""

from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
)
from wtforms.validators import (
    DataRequired,
    EqualTo,
    Length,
    Optional,
    ValidationError,
)

from app.forms import make_choices
from app.utils.validators import is_valid_email

SEMESTER_CHOICES = make_choices(
    [("", "Select semester (optional)")] + [(str(n), f"Semester {n}") for n in range(1, 9)]
)


def _check_email_format(_form, field) -> None:
    if not is_valid_email(field.data):
        raise ValidationError("Please enter a valid email address.")


class RegisterForm(FlaskForm):
    """Public student registration form (always creates a student role)."""

    full_name = StringField(
        "Full Name",
        validators=[
            DataRequired(message="Full name is required."),
            Length(min=2, max=120, message="Name must be 2 to 120 characters."),
        ],
        render_kw={"placeholder": "e.g., Ananya Verma", "autocomplete": "name"},
    )
    email = StringField(
        "College Email",
        validators=[
            DataRequired(message="Email address is required."),
            Length(max=255),
            _check_email_format,
        ],
        render_kw={"placeholder": "you@college.edu", "autocomplete": "email"},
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
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Password is required."),
            Length(min=8, max=128, message="Password must be at least 8 characters."),
        ],
        render_kw={"placeholder": "At least 8 characters", "autocomplete": "new-password"},
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(message="Please confirm your password."),
            EqualTo("password", message="Passwords must match."),
        ],
        render_kw={"placeholder": "Re-enter password", "autocomplete": "new-password"},
    )
    submit = SubmitField("Create Student Account")

    def validate_semester(self, field) -> None:
        if field.data:
            try:
                value = int(field.data)
            except ValueError as exc:
                raise ValidationError("Choose a valid semester (1–8).") from exc
            if not 1 <= value <= 8:
                raise ValidationError("Semester must be between 1 and 8.")


class LoginForm(FlaskForm):
    """Login form for students and admins."""

    email = StringField(
        "Email Address",
        validators=[
            DataRequired(message="Email address is required."),
            Length(max=255),
            _check_email_format,
        ],
        render_kw={"placeholder": "you@college.edu", "autocomplete": "email"},
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Password is required.")],
        render_kw={"placeholder": "Enter your password", "autocomplete": "current-password"},
    )
    remember_me = BooleanField("Keep me signed in")
    submit = SubmitField("Sign In")
