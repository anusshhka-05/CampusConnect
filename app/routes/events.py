"""Public college-event listings and admin-only event management."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import or_

from app.extensions import db
from app.forms.event import EventForm
from app.models import EVENT_CATEGORIES, Event
from app.utils.decorators import admin_required
from app.utils.validators import is_safe_http_url

events_bp = Blueprint("events", __name__, url_prefix="/events")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _is_past(event: Event, now: datetime) -> bool:
    event_date = event.event_date
    if event_date.tzinfo is None:
        event_date = event_date.replace(tzinfo=timezone.utc)
    return event_date < now


@events_bp.route("/")
def index():
    """Browse published events, with admin visibility of drafts."""
    search_q = (request.args.get("q") or "").strip()[:100]
    category = (request.args.get("category") or "").strip()
    period = (request.args.get("period") or "upcoming").strip().lower()
    if category not in EVENT_CATEGORIES:
        category = ""
    if period not in {"upcoming", "past", "all"}:
        period = "upcoming"

    now = _utc_now()
    stmt = db.select(Event)
    if not (current_user.is_authenticated and current_user.is_admin):
        stmt = stmt.filter(
            Event.is_published.is_(True),
            Event.is_moderated_hidden.is_(False),
        )
    if search_q:
        like_term = f"%{search_q}%"
        stmt = stmt.filter(
            or_(
                Event.title.ilike(like_term),
                Event.description.ilike(like_term),
                Event.organizer.ilike(like_term),
                Event.location.ilike(like_term),
            )
        )
    if category:
        stmt = stmt.filter(Event.category == category)
    if period == "upcoming":
        stmt = stmt.filter(Event.event_date >= now).order_by(Event.event_date.asc())
    elif period == "past":
        stmt = stmt.filter(Event.event_date < now).order_by(Event.event_date.desc())
    else:
        stmt = stmt.order_by(Event.event_date.asc())

    events = db.session.scalars(stmt).all()
    event_status = {event.id: _is_past(event, now) for event in events}
    safe_registration_urls = {
        event.id: event.registration_url
        for event in events
        if is_safe_http_url(event.registration_url, max_length=500)
        and event.registration_url
    }
    return render_template(
        "events/list.html",
        events=events,
        event_status=event_status,
        safe_registration_urls=safe_registration_urls,
        categories=EVENT_CATEGORIES,
        search_q=search_q,
        category_filter=category,
        period=period,
    )


@events_bp.route("/<int:event_id>")
def detail(event_id: int):
    """Show published event details; drafts are visible only to administrators."""
    event = db.session.get(Event, event_id)
    if event is None:
        abort(404)
    if not event.is_published and not (
        current_user.is_authenticated and current_user.is_admin
    ):
        abort(404)
    if event.is_moderated_hidden and not (
        current_user.is_authenticated and current_user.is_admin
    ):
        abort(404)

    now = _utc_now()
    safe_registration_url = (
        event.registration_url
        if event.registration_url
        and is_safe_http_url(event.registration_url, max_length=500)
        else None
    )
    return render_template(
        "events/detail.html",
        event=event,
        is_past=_is_past(event, now),
        safe_registration_url=safe_registration_url,
    )


@events_bp.route("/manage")
@admin_required
def manage():
    """List published and draft events for administrators."""
    events = db.session.scalars(
        db.select(Event).order_by(Event.event_date.desc(), Event.id.desc())
    ).all()
    return render_template("events/manage.html", events=events)


@events_bp.route("/manage/new", methods=["GET", "POST"])
@admin_required
def create():
    form = EventForm()
    if form.validate_on_submit():
        event = Event(
            title=form.title.data.strip(),
            description=form.description.data.strip(),
            category=form.category.data,
            event_date=_as_utc(form.event_date.data),
            location=form.location.data.strip(),
            organizer=(form.organizer.data or "").strip() or None,
            registration_url=(form.registration_url.data or "").strip() or None,
            is_demo=bool(form.is_demo.data),
            is_published=bool(form.is_published.data),
            created_by_id=current_user.id,
        )
        db.session.add(event)
        db.session.commit()
        flash(
            "Event created and published."
            if event.is_published
            else "Event saved as an unpublished draft.",
            "success",
        )
        return redirect(url_for("events.manage"))
    return render_template("events/form.html", form=form, is_edit=False)


@events_bp.route("/manage/<int:event_id>/edit", methods=["GET", "POST"])
@admin_required
def edit(event_id: int):
    event = db.session.get(Event, event_id)
    if event is None:
        abort(404)
    form = EventForm(obj=event)
    if form.validate_on_submit():
        event.title = form.title.data.strip()
        event.description = form.description.data.strip()
        event.category = form.category.data
        event.event_date = _as_utc(form.event_date.data)
        event.location = form.location.data.strip()
        event.organizer = (form.organizer.data or "").strip() or None
        event.registration_url = (
            (form.registration_url.data or "").strip() or None
        )
        event.is_demo = bool(form.is_demo.data)
        event.is_published = bool(form.is_published.data)
        db.session.commit()
        flash("Event details updated.", "success")
        return redirect(url_for("events.manage"))
    return render_template(
        "events/form.html", form=form, is_edit=True, event=event
    )


@events_bp.route("/manage/<int:event_id>/toggle-publish", methods=["POST"])
@admin_required
def toggle_publish(event_id: int):
    """Publish or unpublish an event with a CSRF-protected POST."""
    event = db.session.get(Event, event_id)
    if event is None:
        abort(404)
    event.is_published = not event.is_published
    db.session.commit()
    flash(
        "Event published." if event.is_published else "Event unpublished.",
        "success" if event.is_published else "info",
    )
    return redirect(url_for("events.manage"))
