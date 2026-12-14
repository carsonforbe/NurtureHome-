"""Encrypted storage for credential documents.

Files are encrypted with Fernet before they are written, so a stolen disk or backup copy does not
expose a licence, identity document or police clearance. The browser never gets a storage path:
downloads go through an authorised API view.
"""
import base64
import hashlib
import re
import uuid
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponse

from apps.core.api_errors import BusinessError

from .models import NurseDocument

ALLOWED_TYPES = {
    "application/pdf": b"%PDF",
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
}
EXTENSIONS = {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg"}


def _fernet() -> Fernet:
    key = settings.DOCUMENT_ENCRYPTION_KEY or settings.MFA_ENCRYPTION_KEY
    if key:
        try:
            return Fernet(key.encode())
        except (ValueError, TypeError) as exc:
            raise ImproperlyConfigured(
                "DOCUMENT_ENCRYPTION_KEY is not a valid Fernet key."
            ) from exc
    if not settings.DEBUG and settings.ENVIRONMENT not in ("test", "development"):
        raise ImproperlyConfigured(
            "DOCUMENT_ENCRYPTION_KEY must be set outside development and tests."
        )
    digest = hashlib.sha256(f"documents:{settings.SECRET_KEY}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def _sniff(data: bytes) -> str | None:
    for content_type, prefix in ALLOWED_TYPES.items():
        if data.startswith(prefix):
            return content_type
    return None


def _safe_name(raw: str, content_type: str) -> str:
    name = Path(raw or "document").name
    name = re.sub(r"[^A-Za-z0-9._ -]", "", name).strip(". ") or "document"
    if not name.lower().endswith(EXTENSIONS[content_type]):
        name = f"{Path(name).stem[:180]}{EXTENSIONS[content_type]}"
    return name[:200]


def store_upload(*, profile, upload, credential=None) -> NurseDocument:
    data = upload.read(settings.DOCUMENT_MAX_BYTES + 1)
    if len(data) > settings.DOCUMENT_MAX_BYTES:
        raise BusinessError(
            f"Choose a file smaller than {settings.DOCUMENT_MAX_BYTES // (1024 * 1024)} MB.",
            code="document_too_large",
        )
    content_type = _sniff(data)
    if content_type is None:
        raise BusinessError(
            "Upload a PDF, PNG or JPEG file.", code="document_type_not_allowed"
        )

    storage_name = f"credentials/{uuid.uuid4().hex}.enc"
    path = Path(settings.MEDIA_ROOT) / storage_name
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.write_bytes(_fernet().encrypt(data))
        return NurseDocument.objects.create(
            profile=profile,
            credential=credential,
            original_name=_safe_name(upload.name, content_type),
            content_type=content_type,
            size_bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
            storage_name=storage_name,
        )
    except Exception:
        path.unlink(missing_ok=True)
        raise


def read_document(document: NurseDocument) -> bytes:
    path = Path(settings.MEDIA_ROOT) / document.storage_name
    if not path.exists():
        raise BusinessError("The stored file is missing.", code="document_missing", status_code=404)
    try:
        return _fernet().decrypt(path.read_bytes())
    except InvalidToken as exc:
        raise BusinessError(
            "The stored file cannot be read with this key.", code="document_key_invalid"
        ) from exc


def delete_document(document: NurseDocument) -> None:
    path = Path(settings.MEDIA_ROOT) / document.storage_name
    path.unlink(missing_ok=True)
    document.delete()


def file_response(document: NurseDocument, data: bytes) -> HttpResponse:
    response = HttpResponse(data, content_type=document.content_type)
    response["Content-Disposition"] = f'attachment; filename="{document.original_name}"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
