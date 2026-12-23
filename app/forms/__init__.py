"""Flask-WTF form package for server-side validation and CSRF protection."""

from __future__ import annotations

from wtforms.fields.choices import SelectChoice


def make_choices(pairs: list[tuple[str, str]]) -> list[SelectChoice]:
    """Build WTForms 3.3+ `SelectChoice` items to avoid tuple deprecation warnings."""
    return [SelectChoice(value=value, label=label) for value, label in pairs]
