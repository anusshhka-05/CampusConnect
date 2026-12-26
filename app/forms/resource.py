"""Study resource upload form."""

from __future__ import annotations

from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileRequired
from wtforms import IntegerField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Optional


class ResourceUploadForm(FlaskForm):
    """Metadata and file fields for student study material uploads."""

    title = StringField(
        "Resource Title",
        validators=[
            DataRequired(message="A title is required."),
            Length(min=3, max=150),
        ],
    )
    description = TextAreaField(
        "Description",
        validators=[Optional(), Length(max=2000)],
        render_kw={"rows": 3},
    )
    subject = StringField(
        "Subject",
        validators=[
            DataRequired(message="A subject is required."),
            Length(min=2, max=100),
        ],
    )
    semester = IntegerField(
        "Semester",
        validators=[
            DataRequired(message="Select a semester."),
            NumberRange(min=1, max=8, message="Semester must be between 1 and 8."),
        ],
    )
    file = FileField(
        "Study Material",
        validators=[FileRequired(message="Choose a file to upload.")],
    )
    submit = SubmitField("Submit for Review")
