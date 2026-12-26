"""Hackathon team finder, team management, and join-request workflows."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import func, or_, update
from sqlalchemy.exc import IntegrityError

from app.extensions import db, limiter
from app.forms.team import JoinTeamForm, TeamForm
from app.models import Notification, Skill, Team, TeamMember, UserSkill
from app.services.matching import normalize_skill
from app.services.team_matching import compute_team_skill_match

teams_bp = Blueprint("teams", __name__, url_prefix="/teams")


def _require_student() -> None:
    if current_user.is_admin:
        abort(403)


def _student_skills(user_id: int) -> list[str]:
    return list(
        db.session.scalars(
            db.select(Skill.name)
            .join(UserSkill, UserSkill.skill_id == Skill.id)
            .filter(UserSkill.user_id == user_id)
            .order_by(Skill.name.asc())
        ).all()
    )


def _accepted_member_count(team: Team) -> int:
    accepted_count = db.session.scalar(
        db.select(func.count(TeamMember.id)).filter_by(
            team_id=team.id, status="Accepted"
        )
    ) or 0
    owner_is_counted = db.session.scalar(
        db.select(TeamMember.id).filter_by(
            team_id=team.id, user_id=team.owner_id, status="Accepted"
        ).limit(1)
    )
    return int(accepted_count) + (0 if owner_is_counted else 1)


def _clean_skills(raw_skills: str | None) -> str | None:
    unique_skills: dict[str, str] = {}
    for skill in (raw_skills or "").split(","):
        cleaned = " ".join(skill.split())
        if cleaned:
            unique_skills.setdefault(normalize_skill(cleaned), cleaned)
    return ", ".join(unique_skills.values()) or None


def _notify(user_id: int, title: str, message: str, team_id: int) -> None:
    db.session.add(
        Notification(
            user_id=user_id,
            title=title,
            message=message,
            category="team",
            link=f"/teams/{team_id}",
        )
    )


def _owned_team_or_403(team_id: int) -> Team:
    team = db.session.get(Team, team_id)
    if team is None:
        abort(404)
    if team.owner_id != current_user.id:
        abort(403)
    if team.is_moderated_hidden:
        abort(404)
    return team


@teams_bp.route("/")
def index():
    """Browse and filter teams, with personalized deterministic skill matches."""
    search_q = (request.args.get("q") or "").strip()[:100]
    skill_filter = (request.args.get("skill") or "").strip()[:60]
    availability = (request.args.get("availability") or "open").strip().lower()
    if availability not in {"open", "closed", "all"}:
        availability = "open"
    sort_by = (request.args.get("sort") or "latest").strip().lower()

    stmt = db.select(Team)
    if not (current_user.is_authenticated and current_user.is_admin):
        stmt = stmt.filter(Team.is_moderated_hidden.is_(False))
    if search_q:
        like_term = f"%{search_q}%"
        stmt = stmt.filter(
            or_(
                Team.name.ilike(like_term),
                Team.event_name.ilike(like_term),
                Team.description.ilike(like_term),
                Team.required_skills.ilike(like_term),
            )
        )
    teams = db.session.scalars(stmt.order_by(Team.created_at.desc())).all()

    skill_options_map: dict[str, str] = {}
    for team in teams:
        for skill in team.skills_list():
            skill_options_map.setdefault(normalize_skill(skill), skill)
    skill_options = sorted(skill_options_map.values(), key=str.lower)
    if skill_filter:
        target_skill = normalize_skill(skill_filter)
        teams = [
            team
            for team in teams
            if any(
                normalize_skill(skill) == target_skill for skill in team.skills_list()
            )
        ]

    accepted_counts = {team.id: _accepted_member_count(team) for team in teams}
    available = {
        team.id: bool(
            team.is_open and accepted_counts[team.id] < team.max_members
        )
        for team in teams
    }
    if availability == "open":
        teams = [team for team in teams if available[team.id]]
    elif availability == "closed":
        teams = [team for team in teams if not available[team.id]]

    student_skills = _student_skills(current_user.id) if current_user.is_authenticated else []
    matches = {
        team.id: compute_team_skill_match(student_skills, team) for team in teams
    }
    if sort_by == "match" and current_user.is_authenticated:
        teams.sort(
            key=lambda team: (
                -(matches[team.id].score if matches[team.id].score is not None else -1),
                team.name.lower(),
            )
        )
    else:
        sort_by = "latest"
        teams.sort(key=lambda team: (team.created_at, team.id), reverse=True)

    membership_map: dict[int, TeamMember] = {}
    if current_user.is_authenticated and teams:
        memberships = db.session.scalars(
            db.select(TeamMember).filter(
                TeamMember.user_id == current_user.id,
                TeamMember.team_id.in_([team.id for team in teams]),
            )
        ).all()
        membership_map = {membership.team_id: membership for membership in memberships}

    return render_template(
        "teams/list.html",
        teams=teams,
        accepted_counts=accepted_counts,
        available=available,
        matches=matches,
        membership_map=membership_map,
        skill_options=skill_options,
        search_q=search_q,
        skill_filter=skill_filter,
        availability=availability,
        sort_by=sort_by,
        has_student_skills=bool(student_skills),
    )


@teams_bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    """Create a team and its owner's accepted membership atomically."""
    _require_student()
    form = TeamForm()
    if form.validate_on_submit():
        team = Team(
            name=form.name.data.strip(),
            event_name=(form.event_name.data or "").strip() or None,
            description=form.description.data.strip(),
            required_skills=_clean_skills(form.required_skills.data),
            max_members=form.max_members.data,
            owner_id=current_user.id,
            is_open=bool(form.is_open.data),
        )
        db.session.add(team)
        db.session.flush()
        db.session.add(
            TeamMember(
                team_id=team.id,
                user_id=current_user.id,
                role="Owner",
                status="Accepted",
                joined_at=datetime.now(timezone.utc),
            )
        )
        db.session.commit()
        flash("Your team is ready to recruit members.", "success")
        return redirect(url_for("teams.detail", team_id=team.id))
    return render_template("teams/form.html", form=form, is_edit=False)


@teams_bp.route("/<int:team_id>")
def detail(team_id: int):
    """Show team details, membership state, and owner-side join requests."""
    team = db.session.get(Team, team_id)
    if team is None:
        abort(404)
    if team.is_moderated_hidden and not (
        current_user.is_authenticated and current_user.is_admin
    ):
        abort(404)

    accepted_count = _accepted_member_count(team)
    available = team.is_open and accepted_count < team.max_members
    match = None
    membership = None
    pending_requests = []
    accepted_members = []
    if current_user.is_authenticated:
        match = compute_team_skill_match(_student_skills(current_user.id), team)
        membership = db.session.scalar(
            db.select(TeamMember).filter_by(
                team_id=team.id, user_id=current_user.id
            )
        )
        if team.owner_id == current_user.id:
            pending_requests = db.session.scalars(
                db.select(TeamMember)
                .filter_by(team_id=team.id, status="Pending")
                .order_by(TeamMember.created_at.asc())
            ).all()
            accepted_members = db.session.scalars(
                db.select(TeamMember)
                .filter_by(team_id=team.id, status="Accepted")
                .order_by(TeamMember.joined_at.asc())
            ).all()

    return render_template(
        "teams/detail.html",
        team=team,
        match=match,
        membership=membership,
        available=available,
        accepted_count=accepted_count,
        pending_requests=pending_requests,
        accepted_members=accepted_members,
    )


@teams_bp.route("/<int:team_id>/edit", methods=["GET", "POST"])
@login_required
def edit(team_id: int):
    """Allow only the team leader to edit team information and availability."""
    _require_student()
    team = _owned_team_or_403(team_id)
    form = TeamForm(obj=team)
    if form.validate_on_submit():
        accepted_count = _accepted_member_count(team)
        if form.max_members.data < accepted_count:
            form.max_members.errors.append(
                f"Team size cannot be below the {accepted_count} current member(s)."
            )
        elif form.is_open.data and accepted_count >= form.max_members.data:
            form.is_open.errors.append(
                "A full team cannot accept requests. Increase the team size first."
            )
        else:
            team.name = form.name.data.strip()
            team.event_name = (form.event_name.data or "").strip() or None
            team.description = form.description.data.strip()
            team.required_skills = _clean_skills(form.required_skills.data)
            team.max_members = form.max_members.data
            team.is_open = bool(form.is_open.data)
            db.session.commit()
            flash("Team details updated.", "success")
            return redirect(url_for("teams.detail", team_id=team.id))
    return render_template(
        "teams/form.html", form=form, is_edit=True, team=team
    )


@teams_bp.route("/<int:team_id>/request", methods=["POST"])
@login_required
@limiter.limit(
    lambda: current_app.config["RATE_LIMIT_TEAM_JOIN"],
    methods=["POST"],
)
def request_to_join(team_id: int):
    """Create one pending join request, or reopen a previously rejected request."""
    _require_student()
    team = db.session.get(Team, team_id)
    if team is None or team.is_moderated_hidden:
        abort(404)
    if team.owner_id == current_user.id:
        abort(403)

    form = JoinTeamForm()
    if not form.validate_on_submit():
        flash("Please refresh the page and submit a valid join request.", "warning")
        return redirect(url_for("teams.detail", team_id=team.id))

    existing = db.session.scalar(
        db.select(TeamMember).filter_by(team_id=team.id, user_id=current_user.id)
    )
    if existing is not None and existing.status != "Rejected":
        flash(f"You already have a {existing.status.lower()} team request.", "info")
        return redirect(url_for("teams.detail", team_id=team.id))
    if not team.is_open:
        flash("This team is not currently accepting requests.", "warning")
        return redirect(url_for("teams.detail", team_id=team.id))
    if _accepted_member_count(team) >= team.max_members:
        flash("This team has reached its maximum size.", "warning")
        return redirect(url_for("teams.detail", team_id=team.id))

    if existing is None:
        existing = TeamMember(
            team_id=team.id,
            user_id=current_user.id,
            role="Member",
            status="Pending",
            message=(form.message.data or "").strip() or None,
        )
        db.session.add(existing)
    else:
        existing.status = "Pending"
        existing.message = (form.message.data or "").strip() or None
        existing.joined_at = None
    _notify(
        team.owner_id,
        "New team join request",
        f"{current_user.full_name} requested to join '{team.name}'.",
        team.id,
    )
    try:
        db.session.commit()
        flash("Your join request was sent to the team leader.", "success")
    except IntegrityError:
        db.session.rollback()
        flash("A join request already exists for this team.", "info")
    return redirect(url_for("teams.detail", team_id=team.id))


@teams_bp.route(
    "/<int:team_id>/requests/<int:request_id>/accept", methods=["POST"]
)
@login_required
def accept_request(team_id: int, request_id: int):
    """Accept a pending request only while a seat remains available."""
    _require_student()
    team = _owned_team_or_403(team_id)
    member = db.session.get(TeamMember, request_id)
    if member is None or member.team_id != team.id:
        abort(404)
    if member.status != "Pending":
        flash("This join request has already been handled.", "info")
        return redirect(url_for("teams.detail", team_id=team.id))

    # Acquire a write lock before counting seats to serialize concurrent accepts.
    db.session.execute(
        update(Team)
        .where(Team.id == team.id)
        .values(updated_at=Team.updated_at)
    )
    db.session.refresh(team)
    accepted_count = _accepted_member_count(team)
    if not team.is_open or accepted_count >= team.max_members:
        team.is_open = False
        db.session.commit()
        flash("This team has no available seats; the request was not accepted.", "warning")
        return redirect(url_for("teams.detail", team_id=team.id))

    member.status = "Accepted"
    member.joined_at = datetime.now(timezone.utc)
    if accepted_count + 1 >= team.max_members:
        team.is_open = False
    _notify(
        member.user_id,
        "Team join request accepted",
        f"Your request to join '{team.name}' was accepted.",
        team.id,
    )
    db.session.commit()
    flash(f"{member.user.full_name} joined your team.", "success")
    return redirect(url_for("teams.detail", team_id=team.id))


@teams_bp.route(
    "/<int:team_id>/requests/<int:request_id>/reject", methods=["POST"]
)
@login_required
def reject_request(team_id: int, request_id: int):
    """Reject a pending request only when acting as the team leader."""
    _require_student()
    team = _owned_team_or_403(team_id)
    member = db.session.get(TeamMember, request_id)
    if member is None or member.team_id != team.id:
        abort(404)
    if member.status != "Pending":
        flash("This join request has already been handled.", "info")
        return redirect(url_for("teams.detail", team_id=team.id))

    member.status = "Rejected"
    member.joined_at = None
    _notify(
        member.user_id,
        "Team join request declined",
        f"Your request to join '{team.name}' was declined.",
        team.id,
    )
    db.session.commit()
    flash("Join request rejected.", "info")
    return redirect(url_for("teams.detail", team_id=team.id))
