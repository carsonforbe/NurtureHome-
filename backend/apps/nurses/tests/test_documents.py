from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts.models import UserRole
from apps.accounts.tokens import issue_tokens
from apps.audit.models import AuditEvent
from apps.nurses.models import CredentialKind, NurseCredential, NurseDocument, NurseProfile
from conftest import make_user

pytestmark = pytest.mark.django_db

BASE = "/api/v1/nurses/documents"
ADMIN_BASE = "/api/v1/operations/documents"
PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<<>>\n%%EOF\n"


def client_for(user):
    access, _refresh, _session = issue_tokens(user, None, amr=("pwd", "totp"))
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return client


@pytest.fixture
def nurse_with_profile(nurse):
    profile, _ = NurseProfile.objects.get_or_create(user=nurse, defaults={"registration_number": "NCK-1"})
    return profile


@pytest.fixture
def nurse_client(nurse):
    return client_for(nurse)


@pytest.fixture
def admin_client(admin_user):
    return client_for(admin_user)


def upload(client, content=PDF, name="licence.pdf", content_type="application/pdf"):
    return client.post(
        BASE,
        {"file": SimpleUploadedFile(name, content, content_type=content_type)},
        format="multipart",
    )


class TestEncryptedDocuments:
    def test_upload_is_encrypted_and_downloadable(self, tmp_path, nurse_with_profile, nurse_client):
        with override_settings(MEDIA_ROOT=tmp_path):
            response = upload(nurse_client)
            assert response.status_code == 201, response.data
            document = NurseDocument.objects.get(pk=response.data["id"])
            stored = (tmp_path / document.storage_name).read_bytes()
            assert not stored.startswith(b"%PDF")
            assert document.sha256 and document.size_bytes == len(PDF)
            assert response.data["original_name"] == "licence.pdf"

            downloaded = nurse_client.get(f"{BASE}/{document.pk}/download")
            assert downloaded.status_code == 200
            assert downloaded.content == PDF
            assert downloaded["Content-Type"].startswith("application/pdf")
        assert AuditEvent.objects.filter(action="document.uploaded").exists()
        assert AuditEvent.objects.filter(action="document.downloaded").exists()

    def test_unsupported_type_is_refused(self, tmp_path, nurse_with_profile, nurse_client):
        with override_settings(MEDIA_ROOT=tmp_path):
            response = upload(nurse_client, content=b"<html>hello</html>", name="page.html")
        assert response.status_code == 400
        assert response.data["error"]["code"] == "document_type_not_allowed"

    def test_oversize_file_is_refused(self, tmp_path, nurse_with_profile, nurse_client):
        with override_settings(MEDIA_ROOT=tmp_path, DOCUMENT_MAX_BYTES=10):
            response = upload(nurse_client)
        assert response.status_code == 400
        assert response.data["error"]["code"] == "document_too_large"

    def test_another_nurse_cannot_read_the_file(self, tmp_path, nurse_with_profile, nurse_client):
        with override_settings(MEDIA_ROOT=tmp_path):
            document_id = upload(nurse_client).data["id"]
            other = make_user("other.nurse@example.com", role=UserRole.NURSE)
            other_client = client_for(other)
            assert other_client.get(f"{BASE}/{document_id}/download").status_code == 404
            assert other_client.get(BASE).data == []

    def test_administrator_can_read_for_review(self, tmp_path, nurse_with_profile, nurse_client, admin_client):
        with override_settings(MEDIA_ROOT=tmp_path):
            document_id = upload(nurse_client).data["id"]
            response = admin_client.get(f"{ADMIN_BASE}/{document_id}/download")
            assert response.status_code == 200
            assert response.content == PDF
            assert nurse_client.get(f"{ADMIN_BASE}/{document_id}/download").status_code == 403

    def test_document_for_a_verified_credential_is_locked(self, tmp_path, nurse_with_profile, nurse_client):
        credential = NurseCredential.objects.create(
            profile=nurse_with_profile,
            kind=CredentialKind.NURSING_LICENSE,
            title="Nursing licence",
            reference_number="NCK-1",
            status="verified",
        )
        with override_settings(MEDIA_ROOT=tmp_path):
            response = nurse_client.post(
                BASE,
                {
                    "file": SimpleUploadedFile("licence.pdf", PDF, content_type="application/pdf"),
                    "credential_id": str(credential.pk),
                },
                format="multipart",
            )
            assert response.status_code == 201, response.data
            document_id = response.data["id"]
            deleted = nurse_client.delete(f"{BASE}/{document_id}")
            assert deleted.status_code == 409
            assert deleted.data["error"]["code"] == "document_locked"
