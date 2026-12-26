"""Forms for hackathon team creation and join requests."""

from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import BooleanField, IntegerField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Optional


class TeamForm(FlaskForm):
    """Create or edit a team and its recruiting availability."""

    name = StringField(
        "Team Name",
        validators=[
            DataRequired(message="Team name is required."),
            Length(min=3, max=120, message="Team name must be 3 to 120 characters."),
        ],
    )
    event_name = StringField(
        "Hackathon / Project",
        validators=[Optional(), Length(max=150)],
        render_kw={"placeholder": "e.g., Campus Spring Hackathon"},
    )
    description = TextAreaField(
        "Team Description",
        validators=[
            DataRequired(message="Description is required."),
            Length(min=10, max=3000, message="Description must be 10 to 3000 characters."),
        ],
        render_kw={"rows": 5},
    )
    required_skills = StringField(
        "Required Skills (comma-separated)",
        validators=[Optional(), Length(max=500)],
        render_kw={"placeholder": "e.g., Python, UI/UX Design, SQL"},
    )
    max_members = IntegerField(
        "Maximum Team Size (including you)",
        validators=[
            DataRequired(message="Maximum team size is required."),
            NumberRange(min=2, max=10, message="Team size must be between 2 and 10."),
        ],
        default=4,
    )
    is_open = BooleanField("Accepting join requests", default=True)
    submit = SubmitField("Save Team")


class JoinTeamForm(FlaskForm):
    """Optional message accompanying a join request."""

    message = StringField(
        "Message to the Team Leader",
        validators=[Optional(), Length(max=300)],
        render_kw={"placeholder": "Tell the team how you can contribute"},
    )
    submit = SubmitField("Request to Join")
