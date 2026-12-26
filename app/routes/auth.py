"""Authentication routes: registration, login, and logout."""

from __future__ import annotations

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.extensions import db, limiter
from app.forms.auth import LoginForm, RegisterForm
from app.models import Notification, User
from app.utils.validators import is_safe_next_url, normalize_email

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/register", methods=["GET", "POST"])
@limiter.limit(lambda: current_app.config["RATE_LIMIT_REGISTER"], methods=["POST"])
def register():
    """Register a new student account (never grants admin role publicly)."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    form = RegisterForm()
    if form.validate_on_submit():
        email = normalize_email(form.email.data)
        existing = db.session.scalar(
            db.select(User).filter(func.lower(User.email) == email)
        )
        if existing is not None:
            form.email.errors.append("An account with this email already exists.")
            return render_template("auth/register.html", form=form), 400

        semester = int(form.semester.data) if form.semester.data else None
        user = User(
            full_name=form.full_name.data.strip(),
            email=email,
            role="student",  # Security: public registration is ALWAYS student
            branch=(form.branch.data or "").strip() or None,
            semester=semester,
        )
        user.set_password(form.password.data)

        try:
            db.session.add(user)
            db.session.flush()
            db.session.add(
                Notification(
                    user_id=user.id,
                    title="Welcome to CampusConnect!",
                    message=(
                        "Complete your student profile and add your skills so your "
                        "dashboard and recommendations are ready."
                    ),
                    category="info",
                    link="/profile/",
                )
            )
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            form.email.errors.append("An account with this email already exists.")
            return render_template("auth/register.html", form=form), 400

        session.clear()
        login_user(user)
        flash("Account created! Welcome to CampusConnect.", "success")
        return redirect(url_for("dashboard.index"))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit(lambda: current_app.config["RATE_LIMIT_LOGIN"], methods=["POST"])
def login():
    """Authenticate an existing student or admin account."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    form = LoginForm()
    if form.validate_on_submit():
        email = normalize_email(form.email.data)
        user = db.session.scalar(
            db.select(User).filter(func.lower(User.email) == email)
        )

        # Use the same generic message for unknown emails and wrong passwords
        if user is None or not user.check_password(form.password.data):
            flash("Invalid email or password. Please try again.", "danger")
            return render_template("auth/login.html", form=form), 401

        if not user.is_active:
            flash("This account has been deactivated. Contact an administrator.", "danger")
            return render_template("auth/login.html", form=form), 403

        session.clear()
        login_user(user, remember=bool(form.remember_me.data))
        flash(f"Welcome back, {user.full_name}!", "success")

        next_page = request.args.get("next")
        if next_page and is_safe_next_url(next_page):
            return redirect(next_page)
        return redirect(url_for("dashboard.index"))

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """Log out the current user via CSRF-protected POST request."""
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("main.index"))
