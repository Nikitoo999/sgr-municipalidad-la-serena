"""Acceso autenticado a archivos de evidencia."""

import mimetypes
from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.core.files.storage import default_storage
from django.core.exceptions import SuspiciousFileOperation
from django.http import FileResponse


def _safe_storage_name(name):
    if not name or "\\" in name or "\x00" in name:
        return None
    path = PurePosixPath(name)
    if path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        return None
    return str(path)


def legacy_media_storage_name(url):
    parsed = urlsplit(str(url or ""))
    media_url = settings.MEDIA_URL
    if parsed.scheme or parsed.netloc or not parsed.path.startswith(media_url):
        return None
    relative = unquote(parsed.path[len(media_url):])
    return _safe_storage_name(relative)


def evidence_storage_name(evidence):
    if evidence.file:
        return _safe_storage_name(evidence.file.name)
    return legacy_media_storage_name(evidence.image_url)


def protected_file_response(name):
    safe_name = _safe_storage_name(name)
    if safe_name is None:
        return None
    try:
        file_obj = default_storage.open(safe_name, "rb")
    except (FileNotFoundError, OSError, ValueError, SuspiciousFileOperation):
        return None

    content_type = mimetypes.guess_type(safe_name)[0] or "application/octet-stream"
    inline = content_type in {"image/jpeg", "image/png"}
    response = FileResponse(
        file_obj,
        as_attachment=not inline,
        filename=PurePosixPath(safe_name).name,
        content_type=content_type,
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Cross-Origin-Resource-Policy"] = "same-origin"
    return response
