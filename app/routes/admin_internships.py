"""Role-protected Admin routes for managing internship listings.

Deactivating a listing hides it from public browsing while preserving all
existing student application records intact.
"""

from __future__ import annotations

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user
from sqlalchemy import func

from app.extensions import db
from app.forms.internship import InternshipForm
from app.models import Application, Internship
from app.utils.decorators import admin_required

admin_internships_bp = Blueprint(
    "admin_internships", __name__, url_prefix="/admin/internships"
)


@admin_internships_bp.route("/")
@admin_required
def index():
    """List all internship records (active & inactive) with application counts."""
    listings = db.session.scalars(
        db.select(Internship).order_by(Internship.created_at.desc())
    ).all()

    count_rows = db.session.execute(
        db.select(Application.internship_id, func.count(Application.id)).group_by(
            Application.internship_id
        )
    ).all()
    app_counts = {internship_id: int(count) for internship_id, count in count_rows}

    return render_template(
        "admin/internships/list.html",
        listings=listings,
        app_counts=app_counts,
    )


@admin_internships_bp.route("/new", methods=["GET", "POST"])
@admin_required
def create():
    """Create a new internship listing."""
    form = InternshipForm()
    if form.validate_on_submit():
        internship = Internship(
            title=form.title.data.strip(),
            company=form.company.data.strip(),
            location=form.location.data.strip(),
            work_mode=form.work_mode.data,
            stipend=(form.stipend.data or "").strip() or None,
            duration=(form.duration.data or "").strip() or None,
            required_skills=(form.required_skills.data or "").strip() or None,
            deadline=form.deadline.data,
            external_url=(form.external_url.data or "").strip() or None,
            description=form.description.data.strip(),
            is_demo=bool(form.is_demo.data),
            is_active=bool(form.is_active.data),
            created_by_id=current_user.id,
        )
        db.session.add(internship)
        db.session.commit()
        flash(f"Created internship listing '{internship.title}'.", "success")
        return redirect(url_for("admin_internships.index"))

    return render_template("admin/internships/form.html", form=form, is_edit=False)


@admin_internships_bp.route("/<int:internship_id>/edit", methods=["GET", "POST"])
@admin_required
def edit(internship_id: int):
    """Edit an existing internship listing."""
    internship = db.session.get(Internship, internship_id)
    if internship is None:
        abort(404)

    form = InternshipForm(obj=internship)
    if form.validate_on_submit():
        internship.title = form.title.data.strip()
        internship.company = form.company.data.strip()
        internship.location = form.location.data.strip()
        internship.work_mode = form.work_mode.data
        internship.stipend = (form.stipend.data or "").strip() or None
        internship.duration = (form.duration.data or "").strip() or None
        internship.required_skills = (form.required_skills.data or "").strip() or None
        internship.deadline = form.deadline.data
        internship.external_url = (form.external_url.data or "").strip() or None
        internship.description = form.description.data.strip()
        internship.is_demo = bool(form.is_demo.data)
        internship.is_active = bool(form.is_active.data)
        db.session.commit()
        flash(f"Updated listing '{internship.title}'.", "success")
        return redirect(url_for("admin_internships.index"))

    return render_template(
        "admin/internships/form.html",
        form=form,
        is_edit=True,
        internship=internship,
    )


@admin_internships_bp.route("/<int:internship_id>/toggle", methods=["POST"])
@admin_required
def toggle_active(internship_id: int):
    """Activate or deactivate a listing without deleting application history."""
    internship = db.session.get(Internship, internship_id)
    if internship is None:
        abort(404)

    internship.is_active = not internship.is_active
    db.session.commit()
    state = "activated" if internship.is_active else "deactivated (history preserved)"
    flash(f"Listing '{internship.title}' {state}.", "info")
    return redirect(url_for("admin_internships.index"))
