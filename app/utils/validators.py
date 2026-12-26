"""Input validation and URL safety helpers for CampusConnect."""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

from flask import request

# Simple, readable RFC-style email pattern (no extra dependency needed)
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def normalize_email(email: str | None) -> str:
    """Trim whitespace and lowercase an email address for consistent storage."""
    return (email or "").strip().lower()


def is_valid_email(email: str | None) -> bool:
    """Return True if the string looks like a valid email address."""
    cleaned = normalize_email(email)
    return bool(cleaned and len(cleaned) <= 255 and _EMAIL_RE.match(cleaned))


def is_safe_http_url(url: str | None, max_length: int = 500) -> bool:
    """Allow only empty values or valid http/https URLs (blocks javascript: XSS)."""
    cleaned = (url or "").strip()
    if not cleaned:
        return True
    if len(cleaned) > max_length or any(character.isspace() for character in cleaned):
        return False
    try:
        parsed = urlparse(cleaned)
        hostname = parsed.hostname
        _ = parsed.port
    except ValueError:
        return False
    return parsed.scheme in {"http", "https"} and bool(hostname)


def is_safe_next_url(target: str | None) -> bool:
    """Verify a login redirect `next` parameter stays on the same origin."""
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return (
        test_url.scheme in {"http", "https"}
        and ref_url.netloc == test_url.netloc
        and not target.startswith("//")
    )
