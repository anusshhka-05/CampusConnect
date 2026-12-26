"""Guided student input for the career assistant."""

from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import BooleanField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional

from app.forms import make_choices

ASSISTANT_TASKS = (
    ("career_roadmap", "Build a career roadmap"),
    ("internship_fit", "Understand an internship skill gap"),
    ("campus_opportunities", "Find relevant resources and events"),
    ("interview_practice", "Practice for an internship interview"),
)
INTERNSHIP_TASKS = {"internship_fit", "interview_practice"}


class AssistantForm(FlaskForm):
    """Validated one-request assistant form; no conversation is persisted."""

    task = SelectField(
        "What would you like help with?",
        choices=make_choices(list(ASSISTANT_TASKS)),
        validators=[DataRequired()],
    )
    internship_id = SelectField(
        "Choose an active internship (required for internship guidance)",
        choices=make_choices([("", "Choose an eligible internship")]),
        validators=[Optional()],
    )
    question = TextAreaField(
        "What should the guidance focus on?",
        validators=[
            DataRequired(message="Enter a short question or goal."),
            Length(min=5, max=500, message="Use 5 to 500 characters."),
        ],
        render_kw={"rows": 3, "maxlength": 500},
    )
    consent = BooleanField(
        "I consent to sending the limited context described above to Gemini for this request.",
        default=False,
    )
    submit = SubmitField("Get Guidance")
