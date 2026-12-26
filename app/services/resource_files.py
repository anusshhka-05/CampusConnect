"""Validation helpers for private study-resource uploads."""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath

from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


class ResourceFileValidationError(ValueError):
    """A file failed an upload policy or format check."""


@dataclass(frozen=True)
class ValidatedResourceFile:
    """Validated bytes and safe display metadata from one upload."""

    original_filename: str
    extension: str
    content: bytes


_OLE_HEADER = bytes.fromhex("D0CF11E0A1B11AE1")
_PNG_HEADER = bytes.fromhex("89504E470D0A1A0A")


def _valid_zip_container(content: bytes, extension: str) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            members = archive.infolist()
            if not members or len(members) > 10000:
                return False
            names = set()
            for member in members:
                path = PurePosixPath(member.filename)
                if path.is_absolute() or ".." in path.parts or member.flag_bits & 1:
                    return False
                if member.file_size > 100 * 1024 * 1024:
                    return False
                if member.file_size and not member.compress_size:
                    return False
                if member.compress_size and member.file_size / member.compress_size > 200:
                    return False
                names.add(member.filename)
    except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile):
        return False

    if extension == "docx":
        return "[Content_Types].xml" in names and "word/document.xml" in names
    if extension == "pptx":
        return "[Content_Types].xml" in names and "ppt/presentation.xml" in names
    return True


def _valid_content(extension: str, content: bytes) -> bool:
    if extension == "pdf":
        return b"%PDF-" in content[:1024]
    if extension in {"doc", "ppt"}:
        return content.startswith(_OLE_HEADER)
    if extension in {"docx", "pptx", "zip"}:
        return _valid_zip_container(content, extension)
    if extension == "png":
        return content.startswith(_PNG_HEADER) and b"IEND" in content[-16:]
    if extension in {"jpg", "jpeg"}:
        return content.startswith(b"\xff\xd8\xff") and content.endswith(b"\xff\xd9")
    if extension in {"txt", "md"}:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            return False
        return not any(
            ord(character) < 32 and character not in "\t\n\r\f" for character in text
        )
    return False


def validate_resource_upload(
    upload: FileStorage,
    allowed_extensions: set[str],
    max_file_size: int,
) -> ValidatedResourceFile:
    """Check filename, size, configured extension, and basic file signature."""
    safe_name = secure_filename(upload.filename or "")
    if not safe_name:
        raise ResourceFileValidationError("The uploaded file needs a valid filename.")

    extension = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
    normalized_allowed = {item.lower() for item in allowed_extensions}
    if extension not in normalized_allowed:
        raise ResourceFileValidationError(
            "This file type is not allowed. Choose a supported study-material format."
        )

    content = upload.stream.read(max_file_size + 1)
    upload.stream.seek(0)
    if not content:
        raise ResourceFileValidationError("Empty files cannot be uploaded.")
    if len(content) > max_file_size:
        raise ResourceFileValidationError(
            f"Files must be no larger than {max_file_size // (1024 * 1024)} MB."
        )
    if not _valid_content(extension, content):
        raise ResourceFileValidationError(
            "The file contents do not match the selected file type or are invalid."
        )

    return ValidatedResourceFile(
        original_filename=safe_name,
        extension=extension,
        content=content,
    )
