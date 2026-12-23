"""Student profile viewing, editing, and skills management routes."""

from __future__ import annotations

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.forms.profile import AddSkillForm, ProfileForm, UpdateSkillForm
from app.models import Skill, UserSkill

profile_bp = Blueprint("profile", __name__, url_prefix="/profile")


def _compute_profile_completion(user, skill_count: int) -> tuple[int, list[str]]:
    """Calculate profile completion percentage and missing checklist items."""
    checks = [
        ("Full name", bool(user.full_name)),
        ("Branch / Department", bool(user.branch)),
        ("Semester", user.semester is not None),
        ("Short bio", bool(user.bio)),
        ("Interests", bool(user.interests)),
        ("GitHub or LinkedIn URL", bool(user.github_url or user.linkedin_url)),
        ("At least 1 skill", skill_count > 0),
    ]
    done = sum(1 for _, ok in checks if ok)
    missing = [label for label, ok in checks if not ok]
    percent = round((done / len(checks)) * 100)
    return percent, missing


@profile_bp.route("/")
@login_required
def view_profile():
    """Show the logged-in student's profile and skill management controls."""
    user_skills = db.session.scalars(
        db.select(UserSkill)
        .join(Skill)
        .filter(UserSkill.user_id == current_user.id)
        .order_by(Skill.name.asc())
    ).all()
    all_skills = db.session.scalars(
        db.select(Skill).order_by(Skill.name.asc())
    ).all()

    completion_pct, missing_items = _compute_profile_completion(
        current_user, len(user_skills)
    )

    add_skill_form = AddSkillForm()
    update_forms = {
        us.id: UpdateSkillForm(prefix=f"us_{us.id}", proficiency=us.proficiency)
        for us in user_skills
    }

    return render_template(
        "profile/view.html",
        user_skills=user_skills,
        all_skills=all_skills,
        add_skill_form=add_skill_form,
        update_forms=update_forms,
        completion_pct=completion_pct,
        missing_items=missing_items,
    )


@profile_bp.route("/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    """Edit the logged-in student's profile information."""
    form = ProfileForm(
        obj=current_user,
        semester=str(current_user.semester) if current_user.semester else "",
    )

    if form.validate_on_submit():
        current_user.full_name = form.full_name.data.strip()
        current_user.branch = (form.branch.data or "").strip() or None
        current_user.semester = int(form.semester.data) if form.semester.data else None
        current_user.bio = (form.bio.data or "").strip() or None
        current_user.interests = (form.interests.data or "").strip() or None
        current_user.github_url = (form.github_url.data or "").strip() or None
        current_user.linkedin_url = (form.linkedin_url.data or "").strip() or None

        db.session.commit()
        flash("Your profile has been updated.", "success")
        return redirect(url_for("profile.view_profile"))

    return render_template("profile/edit.html", form=form)


@profile_bp.route("/skills/add", methods=["POST"])
@login_required
def add_skill():
    """Add a skill (reusing catalog entries case-insensitively) to current user."""
    form = AddSkillForm()
    if not form.validate_on_submit():
        for field_errors in form.errors.values():
            for message in field_errors:
                flash(message, "danger")
        return redirect(url_for("profile.view_profile"))

    skill_name = form.skill_name.data.strip()
    if not skill_name:
        flash("Please enter a valid skill name.", "danger")
        return redirect(url_for("profile.view_profile"))

    skill = db.session.scalar(
        db.select(Skill).filter(func.lower(Skill.name) == skill_name.lower())
    )
    if skill is None:
        skill = Skill(name=skill_name, category=form.category.data)
        db.session.add(skill)
        db.session.flush()

    existing = db.session.scalar(
        db.select(UserSkill).filter_by(user_id=current_user.id, skill_id=skill.id)
    )
    if existing is not None:
        flash(f"'{skill.name}' is already on your profile.", "warning")
        return redirect(url_for("profile.view_profile"))

    try:
        db.session.add(
            UserSkill(
                user_id=current_user.id,
                skill_id=skill.id,
                proficiency=form.proficiency.data,
            )
        )
        db.session.commit()
        flash(f"Added skill '{skill.name}' ({form.proficiency.data}).", "success")
    except IntegrityError:
        db.session.rollback()
        flash(f"'{skill.name}' is already on your profile.", "warning")

    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/skills/<int:user_skill_id>/update", methods=["POST"])
@login_required
def update_skill(user_skill_id: int):
    """Update proficiency level for one of the current user's skills."""
    user_skill = db.session.get(UserSkill, user_skill_id)
    if user_skill is None:
        abort(404)
    if user_skill.user_id != current_user.id:
        abort(403)

    form = UpdateSkillForm(prefix=f"us_{user_skill_id}")
    if form.validate_on_submit():
        user_skill.proficiency = form.proficiency.data
        db.session.commit()
        flash(
            f"Updated '{user_skill.skill.name}' to {user_skill.proficiency}.",
            "success",
        )
    else:
        flash("Please choose a valid proficiency level.", "danger")

    return redirect(url_for("profile.view_profile"))


@profile_bp.route("/skills/<int:user_skill_id>/delete", methods=["POST"])
@login_required
def delete_skill(user_skill_id: int):
    """Remove a skill from the current user's profile."""
    user_skill = db.session.get(UserSkill, user_skill_id)
    if user_skill is None:
        abort(404)
    if user_skill.user_id != current_user.id:
        abort(403)

    skill_name = user_skill.skill.name
    db.session.delete(user_skill)
    db.session.commit()
    flash(f"Removed '{skill_name}' from your profile.", "info")
    return redirect(url_for("profile.view_profile"))
