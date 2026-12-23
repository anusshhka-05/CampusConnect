"""Reusable route authorization decorators."""

from __future__ import annotations

from functools import wraps

from flask import abort
from flask_login import current_user, login_required


def admin_required(view_func):
    """Allow access only to authenticated users with the `admin` role.

    Unauthenticated visitors are redirected to login (via `@login_required`);
    authenticated non-admin students receive HTTP 403 Forbidden.
    """

    @wraps(view_func)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped
