"""Study-resource browsing, private uploads, and administrator review."""

from __future__ import annotations

import os
import re
import uuid
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import or_, update
from werkzeug.utils import secure_filename

from app.extensions import db, limiter
from app.forms.resource import ResourceUploadForm
from app.models import Notification, Resource
from app.services.resource_files import (
    ResourceFileValidationError,
    validate_resource_upload,
)
from app.utils.decorators import admin_required

resources_bp = Blueprint("resources", __name__, url_prefix="/resources")
_STORED_NAME_RE = re.compile(r"^[0-9a-f]{32}\.[a-z0-9]{1,10}$")


def _require_student() -> None:
    if current_user.is_admin:
        abort(403)


def _upload_folder() -> Path:
    return Path(current_app.config["UPLOAD_FOLDER"]).resolve()


def _notify_uploader(resource: Resource, title: str, message: str) -> None:
    if resource.uploader_id is not None:
        db.session.add(
            Notification(
                user_id=resource.uploader_id,
                title=title,
                message=message,
                category="info",
                link="/resources/mine",
            )
        )


@resources_bp.route("/")
def index():
    """Browse approved resources by search term, subject, and semester."""
    search_q = (request.args.get("q") or "").strip()[:100]
    subject = (request.args.get("subject") or "").strip()[:100]
    semester = request.args.get("semester", type=int)
    if semester is not None and semester not in range(1, 9):
        semester = None

    stmt = db.select(Resource).filter(
        Resource.review_status == "Approved",
        Resource.is_approved.is_(True),
        Resource.is_moderated_hidden.is_(False),
    )
    if search_q:
        like_term = f"%{search_q}%"
        stmt = stmt.filter(
            or_(
                Resource.title.ilike(like_term),
                Resource.description.ilike(like_term),
                Resource.subject.ilike(like_term),
            )
        )
    if subject:
        stmt = stmt.filter(Resource.subject == subject)
    if semester is not None:
        stmt = stmt.filter(Resource.semester == semester)

    subjects = db.session.scalars(
        db.select(Resource.subject)
        .filter(
            Resource.review_status == "Approved",
            Resource.is_approved.is_(True),
            Resource.is_moderated_hidden.is_(False),
        )
        .distinct()
        .order_by(Resource.subject.asc())
    ).all()
    resources = db.session.scalars(
        stmt.order_by(Resource.created_at.desc(), Resource.id.desc())
    ).all()
    return render_template(
        "resources/list.html",
        resources=resources,
        subjects=subjects,
        search_q=search_q,
        subject_filter=subject,
        semester_filter=semester,
    )


@resources_bp.route("/mine")
@login_required
def mine():
    """List a student's own pending, approved, and rejected uploads."""
    _require_student()
    resources = db.session.scalars(
        db.select(Resource)
        .filter_by(uploader_id=current_user.id)
        .order_by(Resource.created_at.desc(), Resource.id.desc())
    ).all()
    return render_template("resources/mine.html", resources=resources)


@resources_bp.route("/upload", methods=["GET", "POST"])
@login_required
@limiter.limit(
    lambda: current_app.config["RATE_LIMIT_UPLOAD"],
    methods=["POST"],
)
def upload():
    """Validate and privately store one student upload pending admin review."""
    if not current_app.config["RESOURCE_UPLOADS_ENABLED"]:
        abort(404)
    _require_student()
    form = ResourceUploadForm()
    if form.validate_on_submit():
        try:
            validated = validate_resource_upload(
                form.file.data,
                current_app.config["ALLOWED_EXTENSIONS"],
                current_app.config["MAX_CONTENT_LENGTH"],
            )
        except ResourceFileValidationError as error:
            form.file.errors.append(str(error))
        else:
            stored_filename = f"{uuid.uuid4().hex}.{validated.extension}"
            folder = _upload_folder()
            folder.mkdir(parents=True, exist_ok=True)
            target_path = folder / stored_filename
            temporary_path = folder / f".{stored_filename}.tmp"
            persisted = False
            try:
                with temporary_path.open("xb") as target_file:
                    target_file.write(validated.content)
                os.replace(temporary_path, target_path)
                resource = Resource(
                    title=form.title.data.strip(),
                    description=(form.description.data or "").strip() or None,
                    subject=form.subject.data.strip(),
                    semester=form.semester.data,
                    original_filename=validated.original_filename,
                    stored_filename=stored_filename,
                    file_size=len(validated.content),
                    file_type=validated.extension,
                    uploader_id=current_user.id,
                    is_approved=False,
                    review_status="Pending",
                )
                db.session.add(resource)
                db.session.commit()
                persisted = True
            except OSError:
                db.session.rollback()
                current_app.logger.exception("Could not store uploaded resource file")
                flash("The resource file could not be stored. Please try again.", "danger")
            finally:
                temporary_path.unlink(missing_ok=True)
                if not persisted:
                    target_path.unlink(missing_ok=True)

            if persisted:
                flash("Resource uploaded and awaiting administrator approval.", "success")
                return redirect(url_for("resources.mine"))

    return render_template(
        "resources/upload.html",
        form=form,
        allowed_extensions=sorted(current_app.config["ALLOWED_EXTENSIONS"]),
    )


@resources_bp.route("/<int:resource_id>/download")
@login_required
def download(resource_id: int):
    """Send only approved files by opaque server-generated name."""
    resource = db.session.get(Resource, resource_id)
    if (
        resource is None
        or resource.review_status != "Approved"
        or not resource.is_approved
        or resource.is_moderated_hidden
        or not _STORED_NAME_RE.fullmatch(resource.stored_filename)
    ):
        abort(404)

    folder = _upload_folder()
    file_path = folder / resource.stored_filename
    if not file_path.is_file():
        abort(404)

    result = db.session.execute(
        update(Resource)
        .where(
            Resource.id == resource.id,
            Resource.review_status == "Approved",
            Resource.is_approved.is_(True),
            Resource.is_moderated_hidden.is_(False),
        )
        .values(download_count=Resource.download_count + 1)
    )
    if result.rowcount != 1:
        db.session.rollback()
        abort(404)
    db.session.commit()

    download_name = secure_filename(resource.original_filename) or (
        f"study-resource.{resource.file_type}"
    )
    response = send_from_directory(
        folder,
        resource.stored_filename,
        as_attachment=True,
        download_name=download_name,
        mimetype="application/octet-stream",
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store"
    return response


@resources_bp.route("/admin/pending")
@admin_required
def pending():
    """Show uploads awaiting moderation to administrators only."""
    resources = db.session.scalars(
        db.select(Resource)
        .filter_by(review_status="Pending")
        .order_by(Resource.created_at.asc())
    ).all()
    return render_template("resources/pending.html", resources=resources)


@resources_bp.route("/admin/<int:resource_id>/approve", methods=["POST"])
@admin_required
def approve(resource_id: int):
    """Approve a pending upload only if its private file still exists."""
    resource = db.session.get(Resource, resource_id)
    if resource is None:
        abort(404)
    if resource.review_status != "Pending":
        flash("This resource has already been reviewed.", "info")
        return redirect(url_for("resources.pending"))
    if not _STORED_NAME_RE.fullmatch(resource.stored_filename) or not (
        _upload_folder() / resource.stored_filename
    ).is_file():
        flash("The uploaded file is missing; this resource cannot be approved.", "danger")
        return redirect(url_for("resources.pending"))

    resource.review_status = "Approved"
    resource.is_approved = True
    _notify_uploader(
        resource,
        "Study resource approved",
        f"'{resource.title}' is now available in the resource library.",
    )
    db.session.commit()
    flash("Resource approved and added to the library.", "success")
    return redirect(url_for("resources.pending"))


@resources_bp.route("/admin/<int:resource_id>/reject", methods=["POST"])
@admin_required
def reject(resource_id: int):
    """Reject a pending upload without deleting its record or private file."""
    resource = db.session.get(Resource, resource_id)
    if resource is None:
        abort(404)
    if resource.review_status != "Pending":
        flash("This resource has already been reviewed.", "info")
        return redirect(url_for("resources.pending"))

    resource.review_status = "Rejected"
    resource.is_approved = False
    _notify_uploader(
        resource,
        "Study resource not approved",
        f"'{resource.title}' was not approved for the resource library.",
    )
    db.session.commit()
    flash("Resource rejected. Its record and private file were preserved.", "info")
    return redirect(url_for("resources.pending"))
