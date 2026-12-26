"""Authenticated career assistant with consented Gemini and local guidance."""

from __future__ import annotations

from flask import (
    Blueprint,
    abort,
    current_app,
    render_template,
    request,
)
from flask_login import current_user, login_required

from app.extensions import limiter
from app.forms import make_choices
from app.forms.assistant import AssistantForm, INTERNSHIP_TASKS
from app.services.assistant import (
    generate_guidance,
    get_eligible_internships,
)

assistant_bp = Blueprint("assistant", __name__, url_prefix="/assistant")


@assistant_bp.before_request
def enforce_assistant_request_limit() -> None:
    """Reject oversized assistant submissions before form parsing."""
    if (
        request.method == "POST"
        and request.content_length is not None
        and request.content_length > current_app.config["AI_MAX_REQUEST_BYTES"]
    ):
        abort(413)


@assistant_bp.errorhandler(413)
def handle_assistant_request_too_large(_error):
    return (
        render_template(
            "errors/error.html",
            code=413,
            title="Assistant Request Too Large",
            message="Shorten your question and submit a smaller request.",
        ),
        413,
    )


@assistant_bp.route("/", methods=["GET", "POST"])
@login_required
@limiter.limit(
    lambda: current_app.config["RATE_LIMIT_ASSISTANT"],
    methods=["POST"],
)
def index():
    """Render local guidance or make one explicitly consented Gemini request."""
    if current_user.is_admin:
        abort(403)

    eligible_internships = get_eligible_internships()
    form = AssistantForm()
    form.internship_id.choices = make_choices(
        [("", "Choose an eligible internship")]
        + [
            (str(item.id), f"{item.title} — {item.company}")
            for item in eligible_internships
        ]
    )

    result = None
    if form.validate_on_submit():
        task = form.task.data
        selected_id = int(form.internship_id.data) if form.internship_id.data else None
        if task in INTERNSHIP_TASKS and selected_id is None:
            form.internship_id.errors.append(
                "Choose an active, non-expired internship for this guidance type."
            )
        else:
            try:
                result = generate_guidance(
                    user=current_user,
                    task=task,
                    question=form.question.data.strip(),
                    consent=bool(form.consent.data),
                    selected_internship_id=selected_id,
                )
            except ValueError as error:
                form.internship_id.errors.append(str(error))

    if request.method == "POST":
        form.consent.data = False

    return render_template(
        "assistant/index.html",
        form=form,
        result=result,
        eligible_internships=eligible_internships,
        gemini_configured=bool(
            (current_app.config.get("GEMINI_API_KEY") or "").strip()
            and (current_app.config.get("GEMINI_MODEL") or "").strip()
        ),
    )
