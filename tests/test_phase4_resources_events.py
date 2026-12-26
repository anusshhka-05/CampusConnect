"""Phase 4 tests: private study resources and college event management."""

from __future__ import annotations

import io
import sqlite3
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.extensions import db
from app.models import Event, Notification, Resource, User
from scripts.migrate_phase4 import migrate_phase4_sqlite


def _user(db_session, email: str, role: str = "student") -> User:
    user = User(
        full_name=email.split("@")[0].title(),
        email=email,
        role=role,
        branch="Computer Science",
        semester=4,
    )
    user.set_password("SecurePass123!")
    db_session.add(user)
    db_session.commit()
    return user


def _login(client, email: str) -> None:
    response = client.post(
        "/auth/login",
        data={"email": email, "password": "SecurePass123!"},
    )
    assert response.status_code == 302


def _upload_data(
    content: bytes = b"Lecture notes for databases.\n",
    filename: str = "database-notes.txt",
    **overrides,
):
    data = {
        "title": "Database Lecture Notes",
        "description": "A concise guide to relational databases.",
        "subject": "Databases",
        "semester": "4",
    }
    data.update(overrides)
    data["file"] = (io.BytesIO(content), filename)
    return data


def _event(db_session, creator: User, **overrides) -> Event:
    values = {
        "title": "Campus Workshop",
        "description": "A workshop with practical campus technology activities.",
        "category": "Workshop",
        "event_date": datetime.now(timezone.utc) + timedelta(days=5),
        "location": "Innovation Hall",
        "organizer": "Student Council",
        "registration_url": "https://events.example.edu/register",
        "created_by_id": creator.id,
        "is_demo": False,
        "is_published": True,
    }
    values.update(overrides)
    event = Event(**values)
    db_session.add(event)
    db_session.commit()
    return event


def _event_form_data(**overrides):
    data = {
        "title": "Campus Accessibility Workshop",
        "description": "Learn practical accessibility testing for student projects.",
        "category": "Workshop",
        "event_date": "2099-06-20T14:30",
        "location": "Innovation Hall",
        "organizer": "Student Council",
        "registration_url": "https://events.example.edu/register",
        "is_demo": "",
        "is_published": "y",
    }
    data.update(overrides)
    return data


def test_valid_upload_is_private_pending_and_filterable(client, db_session, app):
    student = _user(db_session, "resource-student@example.edu")
    _login(client, student.email)

    response = client.post("/resources/upload", data=_upload_data(), follow_redirects=True)
    assert response.status_code == 200
    assert "awaiting administrator approval" in response.get_data(as_text=True)

    resource = db_session.scalar(db.select(Resource))
    assert resource is not None
    assert resource.review_status == "Pending"
    assert resource.is_approved is False
    assert resource.uploader_id == student.id
    assert resource.stored_filename != resource.original_filename
    assert Path(resource.stored_filename).name == resource.stored_filename
    assert len(resource.stored_filename.split(".", 1)[0]) == 32
    stored_path = Path(app.config["UPLOAD_FOLDER"]) / resource.stored_filename
    assert stored_path.read_bytes() == b"Lecture notes for databases.\n"
    assert "static" not in stored_path.parts
    assert client.get("/resources/").status_code == 200
    assert resource.title not in client.get("/resources/").get_data(as_text=True)
    mine = client.get("/resources/mine")
    assert resource.title in mine.get_data(as_text=True)
    assert resource.review_status in mine.get_data(as_text=True)


def test_upload_rejects_empty_invalid_extension_invalid_content_and_metadata(
    client, db_session
):
    student = _user(db_session, "invalid-upload@example.edu")
    _login(client, student.email)

    cases = [
        (_upload_data(content=b"", filename="empty.txt"), "Empty files cannot be uploaded."),
        (_upload_data(filename="notes.exe"), "This file type is not allowed."),
        (_upload_data(content=b"not a pdf", filename="spoof.pdf"), "contents do not match"),
        (_upload_data(semester="9"), "Semester must be between 1 and 8."),
        (_upload_data(title=" "), "A title is required."),
    ]
    for payload, expected_message in cases:
        response = client.post("/resources/upload", data=payload)
        assert response.status_code == 200
        assert expected_message in response.get_data(as_text=True)
    assert db_session.scalar(db.select(db.func.count(Resource.id))) == 0


def test_upload_request_limit_returns_branded_413(client, db_session, app):
    student = _user(db_session, "large-upload@example.edu")
    _login(client, student.email)
    app.config["MAX_CONTENT_LENGTH"] = 512

    response = client.post(
        "/resources/upload",
        data=_upload_data(content=b"x" * 2048),
    )
    assert response.status_code == 413
    assert "Upload Too Large" in response.get_data(as_text=True)
    assert db_session.scalar(db.select(db.func.count(Resource.id))) == 0


def test_docx_upload_accepts_valid_zip_and_rejects_malformed_zip(client, db_session):
    student = _user(db_session, "document-upload@example.edu")
    _login(client, student.email)
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<document/>")

    valid = client.post(
        "/resources/upload",
        data=_upload_data(content=stream.getvalue(), filename="notes.docx"),
        follow_redirects=True,
    )
    assert valid.status_code == 200
    assert db_session.scalar(db.select(Resource)).file_type == "docx"

    malformed = client.post(
        "/resources/upload",
        data=_upload_data(content=b"not a zip", filename="broken.docx"),
    )
    assert "contents do not match" in malformed.get_data(as_text=True)
    assert db_session.scalar(db.select(db.func.count(Resource.id))) == 1


def test_admin_approval_rejection_download_and_notifications(client, db_session, app):
    student = _user(db_session, "uploader@example.edu")
    admin = _user(db_session, "moderator@example.edu", role="admin")
    _login(client, student.email)
    client.post("/resources/upload", data=_upload_data())
    approved = db_session.scalar(db.select(Resource))
    client.post("/auth/logout")

    assert client.get("/resources/admin/pending").status_code == 302
    assert client.get(f"/resources/{approved.id}/download").status_code == 302
    _login(client, admin.email)
    assert client.post(f"/resources/admin/{approved.id}/approve").status_code == 302
    db_session.refresh(approved)
    assert (approved.review_status, approved.is_approved) == ("Approved", True)
    notification = db_session.scalar(
        db.select(Notification).filter_by(
            user_id=student.id, title="Study resource approved"
        )
    )
    assert notification is not None
    assert client.get("/resources/admin/pending").status_code == 200
    client.post("/auth/logout")

    _login(client, student.email)
    downloaded = client.get(f"/resources/{approved.id}/download")
    assert downloaded.status_code == 200
    assert downloaded.data == b"Lecture notes for databases.\n"
    assert downloaded.headers["X-Content-Type-Options"] == "nosniff"
    assert downloaded.headers["Cache-Control"] == "private, no-store"
    assert approved.original_filename in downloaded.headers["Content-Disposition"]
    db_session.refresh(approved)
    assert approved.download_count == 1
    assert Path(app.config["UPLOAD_FOLDER"]).resolve() != Path(app.static_folder).resolve()

    rejected = Resource(
        title="Rejected notes",
        subject="Networks",
        semester=3,
        original_filename="network-notes.txt",
        stored_filename="a" * 32 + ".txt",
        file_size=5,
        file_type="txt",
        uploader_id=student.id,
    )
    db_session.add(rejected)
    db_session.commit()
    (Path(app.config["UPLOAD_FOLDER"]) / rejected.stored_filename).write_bytes(b"notes")
    client.post("/auth/logout")
    _login(client, admin.email)
    assert client.post(f"/resources/admin/{rejected.id}/reject").status_code == 302
    db_session.refresh(rejected)
    assert rejected.review_status == "Rejected"
    assert rejected.is_approved is False
    assert client.get(f"/resources/{rejected.id}/download").status_code == 404


def test_resource_admin_permissions_path_safety_and_missing_file(client, db_session):
    student = _user(db_session, "ordinary-student@example.edu")
    resource = Resource(
        title="Unsafe legacy file",
        subject="Security",
        semester=2,
        original_filename="../../secret.txt",
        stored_filename="../secret.txt",
        file_size=5,
        file_type="txt",
        uploader_id=student.id,
        review_status="Approved",
        is_approved=True,
    )
    db_session.add(resource)
    db_session.commit()
    _login(client, student.email)

    assert client.get("/resources/admin/pending").status_code == 403
    assert client.post(f"/resources/admin/{resource.id}/approve").status_code == 403
    assert client.post(f"/resources/admin/{resource.id}/reject").status_code == 403
    assert client.get(f"/resources/{resource.id}/download").status_code == 404

    resource.stored_filename = "b" * 32 + ".txt"
    db_session.commit()
    assert client.get(f"/resources/{resource.id}/download").status_code == 404


def test_resource_search_filters_and_admin_cannot_upload(client, db_session):
    admin = _user(db_session, "resource-admin@example.edu", role="admin")
    resource = Resource(
        title="Approved Algorithms Notes",
        subject="Algorithms",
        semester=5,
        original_filename="algorithms.txt",
        stored_filename="c" * 32 + ".txt",
        file_size=5,
        file_type="txt",
        review_status="Approved",
        is_approved=True,
    )
    db_session.add(resource)
    db_session.commit()
    _login(client, admin.email)

    assert client.get("/resources/?q=Algorithms&semester=5").status_code == 200
    results = client.get("/resources/?subject=Algorithms").get_data(as_text=True)
    assert resource.title in results
    assert client.get("/resources/upload").status_code == 403


def test_event_admin_creation_url_validation_publication_and_edit(client, db_session):
    admin = _user(db_session, "event-admin@example.edu", role="admin")
    student = _user(db_session, "event-student@example.edu")
    _login(client, admin.email)

    invalid_url = client.post(
        "/events/manage/new",
        data=_event_form_data(registration_url="javascript:alert(1)"),
    )
    assert invalid_url.status_code == 200
    assert "valid registration URL" in invalid_url.get_data(as_text=True)
    malformed_url = client.post(
        "/events/manage/new",
        data=_event_form_data(registration_url="http://[invalid"),
    )
    assert malformed_url.status_code == 200
    assert "valid registration URL" in malformed_url.get_data(as_text=True)
    assert db_session.scalar(db.select(db.func.count(Event.id))) == 0

    created = client.post(
        "/events/manage/new",
        data=_event_form_data(is_published=""),
        follow_redirects=True,
    )
    assert created.status_code == 200
    event = db_session.scalar(db.select(Event))
    assert event is not None
    assert event.is_published is False
    assert event.created_by_id == admin.id
    assert client.get(f"/events/{event.id}").status_code == 200

    client.post("/auth/logout")
    _login(client, student.email)
    assert event.title not in client.get("/events/").get_data(as_text=True)
    assert client.get(f"/events/{event.id}").status_code == 404
    assert client.get("/events/manage").status_code == 403
    assert client.post(f"/events/manage/{event.id}/toggle-publish").status_code == 403

    client.post("/auth/logout")
    _login(client, admin.email)
    assert client.post(f"/events/manage/{event.id}/toggle-publish").status_code == 302
    db_session.refresh(event)
    assert event.is_published is True
    public = client.get(f"/events/{event.id}")
    assert public.status_code == 200
    assert "Open Registration Link" in public.get_data(as_text=True)

    updated = client.post(
        f"/events/manage/{event.id}/edit",
        data=_event_form_data(
            title="Updated Accessibility Workshop",
            registration_url="https://events.example.edu/updated",
        ),
        follow_redirects=True,
    )
    assert updated.status_code == 200
    db_session.refresh(event)
    assert event.title == "Updated Accessibility Workshop"
    assert event.registration_url == "https://events.example.edu/updated"


def test_event_browse_search_category_past_upcoming_and_admin_drafts(
    client, db_session
):
    admin = _user(db_session, "event-browser-admin@example.edu", role="admin")
    upcoming = _event(db_session, admin, title="Upcoming Python Workshop")
    past = _event(
        db_session,
        admin,
        title="Past Design Seminar",
        category="Seminar",
        event_date=datetime.now(timezone.utc) - timedelta(days=4),
    )
    draft = _event(
        db_session,
        admin,
        title="Unpublished Student Event",
        is_published=False,
    )
    _login(client, "event-browser-admin@example.edu")

    listing = client.get("/events/?q=Python&category=Workshop&period=upcoming")
    assert upcoming.title in listing.get_data(as_text=True)
    assert past.title not in listing.get_data(as_text=True)
    assert draft.title not in listing.get_data(as_text=True)
    assert past.title in client.get("/events/?period=past").get_data(as_text=True)
    assert draft.title in client.get("/events/?period=all").get_data(as_text=True)
    assert "Unpublished draft" in client.get(f"/events/{draft.id}").get_data(as_text=True)

    client.post("/auth/logout")
    _user(db_session, "event-public-student@example.edu")
    _login(client, "event-public-student@example.edu")
    public_events = client.get("/events/?period=all").get_data(as_text=True)
    assert upcoming.title in public_events
    assert past.title in public_events
    assert draft.title not in public_events
    assert client.get(f"/events/{draft.id}").status_code == 404


def test_dashboard_shows_only_published_upcoming_events(client, db_session):
    student = _user(db_session, "dashboard-events@example.edu")
    admin = _user(db_session, "dashboard-event-admin@example.edu", role="admin")
    upcoming = _event(db_session, admin, title="Dashboard Upcoming Event")
    _event(
        db_session,
        admin,
        title="Dashboard Past Event",
        event_date=datetime.now(timezone.utc) - timedelta(days=1),
    )
    _event(
        db_session,
        admin,
        title="Dashboard Draft Event",
        is_published=False,
    )
    _login(client, student.email)

    response = client.get("/dashboard/")
    html = response.get_data(as_text=True)
    assert upcoming.title in html
    assert "Dashboard Past Event" not in html
    assert "Dashboard Draft Event" not in html
    assert "/events/" in html


def test_phase4_sqlite_migration_is_idempotent_and_preserves_legacy_rows(tmp_path):
    database_path = tmp_path / "legacy.db"
    with sqlite3.connect(database_path) as conn:
        conn.execute(
            """
            CREATE TABLE resources (
                id INTEGER PRIMARY KEY,
                is_approved BOOLEAN NOT NULL,
                uploader_id INTEGER
            )
            """
        )
        conn.executemany(
            "INSERT INTO resources (id, is_approved) VALUES (?, ?)",
            [(1, 1), (2, 0)],
        )
        conn.commit()

    assert migrate_phase4_sqlite(database_path) is True
    assert migrate_phase4_sqlite(database_path) is False
    with sqlite3.connect(database_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM resources").fetchone()[0] == 2
        assert conn.execute(
            "SELECT id, review_status FROM resources ORDER BY id"
        ).fetchall() == [(1, "Approved"), (2, "Pending")]
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_admin_event_publish_action_requires_csrf_token(app, db_session):
    admin = _user(db_session, "csrf-event-admin@example.edu", role="admin")
    event = _event(db_session, admin, is_published=False)
    app.config["WTF_CSRF_ENABLED"] = True
    client = app.test_client()
    with client.session_transaction() as session:
        session["_user_id"] = str(admin.id)
        session["_fresh"] = True

    response = client.post(f"/events/manage/{event.id}/toggle-publish")
    assert response.status_code == 400
    db_session.refresh(event)
    assert event.is_published is False
