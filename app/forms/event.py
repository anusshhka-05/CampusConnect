"""Admin form for creating and managing college events."""

from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import BooleanField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.fields.datetime import DateTimeLocalField
from wtforms.validators import DataRequired, Length, Optional, ValidationError

from app.forms import make_choices
from app.models import EVENT_CATEGORIES
from app.utils.validators import is_safe_http_url


def _validate_registration_url(_form, field) -> None:
    if field.data and not is_safe_http_url(field.data, max_length=500):
        raise ValidationError("Enter a valid registration URL starting with http:// or https://.")


class EventForm(FlaskForm):
    """Validated event details and publication controls."""

    title = StringField(
        "Event Title",
        validators=[DataRequired(), Length(min=3, max=150)],
    )
    description = TextAreaField(
        "Description",
        validators=[DataRequired(), Length(min=10, max=4000)],
        render_kw={"rows": 5},
    )
    category = SelectField(
        "Category",
        choices=make_choices([(item, item) for item in EVENT_CATEGORIES]),
        validators=[DataRequired()],
    )
    event_date = DateTimeLocalField(
        "Date and Time (UTC)",
        format="%Y-%m-%dT%H:%M",
        validators=[DataRequired(message="Choose an event date and time.")],
    )
    location = StringField(
        "Location",
        validators=[DataRequired(), Length(min=2, max=150)],
    )
    organizer = StringField(
        "Organizer",
        validators=[Optional(), Length(max=120)],
    )
    registration_url = StringField(
        "Registration URL",
        validators=[Optional(), Length(max=500), _validate_registration_url],
    )
    is_demo = BooleanField("Mark as fictional SAMPLE event")
    is_published = BooleanField("Published and visible to students")
    submit = SubmitField("Save Event")
