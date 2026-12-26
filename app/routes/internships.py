"""Internship Portal routes: browse, search, filter, sort, save, and apply."""

from __future__ import annotations

import math
from datetime import date, datetime, timezone

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Application, Internship, Notification, Skill, UserSkill
from app.models.internship import WORK_MODES
from app.services.matching import (
    compute_skill_match,
    normalize_skill,
    parse_stipend_amount,
)
from app.utils.validators import is_safe_next_url

internships_bp = Blueprint("internships", __name__, url_prefix="/internships")

PER_PAGE = 6


def _get_student_skill_names(user_id: int) -> list[str]:
    """Fetch the logged-in student's skill names from the database."""
    rows = db.session.scalars(
        db.select(Skill.name)
        .join(UserSkill, UserSkill.skill_id == Skill.id)
        .filter(UserSkill.user_id == user_id)
        .order_by(Skill.name.asc())
    ).all()
    return list(rows)


def _matches_stipend_filter(item: Internship, stipend_filter: str) -> bool:
    """Filter listings cleanly using parsed monthly stipend values."""
    if not stipend_filter or stipend_filter == "any":
        return True
    amount = parse_stipend_amount(item.stipend)
    if stipend_filter == "paid":
        return amount is not None and amount > 0
    if stipend_filter == "unpaid":
        return amount is None or amount == 0
    if stipend_filter == "10000":
        return amount is not None and amount >= 10000
    if stipend_filter == "15000":
        return amount is not None and amount >= 15000
    return True


def _redirect_back_or_detail(internship_id: int):
    next_url = request.form.get("next") or request.args.get("next")
    if next_url and is_safe_next_url(next_url):
        return redirect(next_url)
    return redirect(url_for("internships.detail", internship_id=internship_id))


@internships_bp.route("/")
def index():
    """Browse active internships with search, filters, sorting, and pagination."""
    search_q = (request.args.get("q") or "").strip()
    work_mode = (request.args.get("work_mode") or "").strip()
    location = (request.args.get("location") or "").strip()
    skill_filter = (request.args.get("skill") or "").strip()
    stipend_filter = (request.args.get("stipend") or "any").strip().lower()
    deadline_filter = (request.args.get("status") or "all").strip().lower()
    sort_by = (request.args.get("sort") or "latest").strip().lower()
    page = max(1, request.args.get("page", 1, type=int) or 1)

    # Fetch dropdown options from all active listings
    active_all = db.session.scalars(
        db.select(Internship).filter(
            Internship.is_active.is_(True),
            Internship.is_moderated_hidden.is_(False),
        )
    ).all()
    location_options = sorted({i.location for i in active_all if i.location})
    skill_options_map: dict[str, str] = {}
    for listing in active_all:
        for s in listing.skills_list():
            skill_options_map.setdefault(s.lower(), s)
    skill_options = sorted(skill_options_map.values(), key=str.lower)

    # Build SQLAlchemy query (parameterized — safe against SQL injection)
    stmt = db.select(Internship).filter(
        Internship.is_active.is_(True),
        Internship.is_moderated_hidden.is_(False),
    )

    if search_q:
        like_term = f"%{search_q}%"
        stmt = stmt.filter(
            or_(
                Internship.title.ilike(like_term),
                Internship.company.ilike(like_term),
                Internship.required_skills.ilike(like_term),
                Internship.description.ilike(like_term),
            )
        )

    if work_mode in WORK_MODES:
        stmt = stmt.filter(Internship.work_mode == work_mode)

    if location:
        stmt = stmt.filter(Internship.location == location)

    today = date.today()
    if deadline_filter == "open":
        stmt = stmt.filter(
            or_(Internship.deadline.is_(None), Internship.deadline >= today)
        )
    elif deadline_filter == "expired":
        stmt = stmt.filter(
            Internship.deadline.is_not(None), Internship.deadline < today
        )

    listings = db.session.scalars(stmt).all()

    # Apply exact normalized skill & stipend filters cleanly in Python
    if skill_filter:
        target_skill = normalize_skill(skill_filter)
        listings = [
            item
            for item in listings
            if any(normalize_skill(s) == target_skill for s in item.skills_list())
        ]

    if stipend_filter != "any":
        listings = [
            item for item in listings if _matches_stipend_filter(item, stipend_filter)
        ]

    # Logged-in students get deterministic skill matches + existing tracking status
    student_skills: list[str] = []
    user_applications: dict[int, Application] = {}
    if current_user.is_authenticated:
        student_skills = _get_student_skill_names(current_user.id)
        apps = db.session.scalars(
            db.select(Application).filter(Application.user_id == current_user.id)
        ).all()
        user_applications = {app_row.internship_id: app_row for app_row in apps}

    match_map = {
        item.id: compute_skill_match(student_skills, item)
        for item in listings
    }

    # Sorting
    if sort_by == "deadline":
        listings.sort(
            key=lambda i: (
                i.is_expired,
                i.deadline or date.max,
                i.title.lower(),
            )
        )
    elif sort_by == "match" and current_user.is_authenticated:
        listings.sort(
            key=lambda i: (
                i.is_expired,
                -(match_map[i.id].score if match_map[i.id].score is not None else -1),
                i.deadline or date.max,
                i.title.lower(),
            )
        )
    else:
        sort_by = "latest"
        listings.sort(key=lambda i: (i.created_at, i.id), reverse=True)

    # Pagination
    total_results = len(listings)
    total_pages = max(1, math.ceil(total_results / PER_PAGE))
    if page > total_pages:
        page = total_pages
    start_idx = (page - 1) * PER_PAGE
    page_items = listings[start_idx : start_idx + PER_PAGE]

    # Preserve current filter/sort params when generating pagination URLs
    filter_args = {
        "q": search_q or None,
        "work_mode": work_mode or None,
        "location": location or None,
        "skill": skill_filter or None,
        "stipend": stipend_filter if stipend_filter != "any" else None,
        "status": deadline_filter if deadline_filter != "all" else None,
        "sort": sort_by if sort_by != "latest" else None,
    }
    clean_filter_args = {k: v for k, v in filter_args.items() if v is not None}

    return render_template(
        "internships/list.html",
        internships=page_items,
        match_map=match_map,
        user_applications=user_applications,
        has_student_skills=bool(student_skills),
        total_results=total_results,
        page=page,
        total_pages=total_pages,
        filter_args=clean_filter_args,
        search_q=search_q,
        work_mode=work_mode,
        location=location,
        skill_filter=skill_filter,
        stipend_filter=stipend_filter,
        deadline_filter=deadline_filter,
        sort_by=sort_by,
        work_modes=WORK_MODES,
        location_options=location_options,
        skill_options=skill_options,
    )


@internships_bp.route("/<int:internship_id>")
def detail(internship_id: int):
    """Show full details, skill-match breakdown, and tracking controls."""
    internship = db.session.get(Internship, internship_id)
    if internship is None:
        abort(404)
    if internship.is_moderated_hidden and not (
        current_user.is_authenticated and current_user.is_admin
    ):
        abort(404)

    application = None
    match_result = None
    if current_user.is_authenticated:
        application = db.session.scalar(
            db.select(Application).filter_by(
                user_id=current_user.id, internship_id=internship.id
            )
        )
        student_skills = _get_student_skill_names(current_user.id)
        match_result = compute_skill_match(student_skills, internship)

    # Hide deactivated listings unless viewer is admin or already tracked it
    if not internship.is_active and not (
        (current_user.is_authenticated and current_user.is_admin)
        or application is not None
    ):
        abort(404)

    return render_template(
        "internships/detail.html",
        internship=internship,
        application=application,
        match_result=match_result,
    )


@internships_bp.route("/<int:internship_id>/save", methods=["POST"])
@login_required
def save(internship_id: int):
    """Save an active internship to the student's tracker."""
    internship = db.session.get(Internship, internship_id)
    if (
        internship is None
        or not internship.is_active
        or internship.is_moderated_hidden
    ):
        abort(404)

    existing = db.session.scalar(
        db.select(Application).filter_by(
            user_id=current_user.id, internship_id=internship.id
        )
    )
    if existing is not None:
        flash(
            f"This internship is already in your tracker ({existing.status}).",
            "info",
        )
        return _redirect_back_or_detail(internship.id)

    try:
        db.session.add(
            Application(
                user_id=current_user.id,
                internship_id=internship.id,
                status="Saved",
            )
        )
        db.session.commit()
        flash("Internship saved to your tracker.", "success")
    except IntegrityError:
        db.session.rollback()
        flash("This internship is already saved.", "info")

    return _redirect_back_or_detail(internship.id)


@internships_bp.route("/<int:internship_id>/unsave", methods=["POST"])
@login_required
def unsave(internship_id: int):
    """Remove a Saved internship record (never deletes Applied+ records)."""
    existing = db.session.scalar(
        db.select(Application).filter_by(
            user_id=current_user.id, internship_id=internship_id
        )
    )
    if existing is None:
        flash("This internship is not currently saved.", "info")
        return _redirect_back_or_detail(internship_id)

    if existing.status != "Saved":
        flash(
            f"Cannot unsave because status is '{existing.status}'. "
            "Manage it in your Application Tracker instead.",
            "warning",
        )
        return _redirect_back_or_detail(internship_id)

    db.session.delete(existing)
    db.session.commit()
    flash("Removed from saved internships.", "info")
    return _redirect_back_or_detail(internship_id)


@internships_bp.route("/<int:internship_id>/apply", methods=["POST"])
@login_required
def mark_applied(internship_id: int):
    """Manually mark an open, active internship as Applied in the tracker."""
    internship = db.session.get(Internship, internship_id)
    if (
        internship is None
        or not internship.is_active
        or internship.is_moderated_hidden
    ):
        abort(404)

    if internship.is_expired:
        flash(
            "This internship deadline has passed. New applications are blocked "
            "for expired listings.",
            "danger",
        )
        return _redirect_back_or_detail(internship.id)

    existing = db.session.scalar(
        db.select(Application).filter_by(
            user_id=current_user.id, internship_id=internship.id
        )
    )

    now = datetime.now(timezone.utc)
    if existing is None:
        try:
            db.session.add(
                Application(
                    user_id=current_user.id,
                    internship_id=internship.id,
                    status="Applied",
                    applied_at=now,
                )
            )
            db.session.add(
                Notification(
                    user_id=current_user.id,
                    title="Application tracked manually",
                    message=(
                        f"Marked '{internship.title}' as Applied in your tracker. "
                        "Remember to submit on the company's external link if you haven't already."
                    ),
                    category="info",
                    link=f"/internships/{internship.id}",
                )
            )
            db.session.commit()
            flash(
                "Marked as Applied in your tracker. Note: CampusConnect does not "
                "submit applications externally — use the company link to apply.",
                "success",
            )
        except IntegrityError:
            db.session.rollback()
            flash("An application record already exists for this internship.", "info")
    elif existing.status == "Saved":
        existing.status = "Applied"
        existing.applied_at = existing.applied_at or now
        db.session.add(
            Notification(
                user_id=current_user.id,
                title="Application status updated",
                message=(
                    f"Moved '{internship.title}' from Saved to Applied. "
                    "Complete the form on the external link if needed."
                ),
                category="info",
                link=f"/applications/",
            )
        )
        db.session.commit()
        flash(
            "Moved from Saved to Applied in your tracker. Remember to complete "
            "any external application form separately.",
            "success",
        )
    else:
        flash(
            f"You are already tracking this internship as '{existing.status}'.",
            "info",
        )

    return _redirect_back_or_detail(internship.id)
