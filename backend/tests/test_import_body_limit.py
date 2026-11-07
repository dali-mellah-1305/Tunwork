"""Plafond de corps de l'import de CV, applique avant l'analyse multipart (OCR-05)."""

import io

import pytest
from docx import Document

from app.core.config import settings
from app.services import cv_import_service

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def _docx(paragraphs=("Jean Dupont",)) -> bytes:
    document = Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


@pytest.fixture
def small_limit(monkeypatch):
    monkeypatch.setattr(settings, "MAX_IMPORT_FILE_SIZE_MB", 1)
    monkeypatch.setattr(settings, "CV_IMPORT_RATE_LIMIT_PER_MINUTE", 0)
    monkeypatch.setattr(settings, "CV_IMPORT_DEVICE_RATE_LIMIT_PER_MINUTE", 0)
    calls = []
    monkeypatch.setattr(
        cv_import_service, "extract_document", lambda upload, content: calls.append(1) or pytest.fail("route atteinte")
    )
    return calls


def test_declared_content_length_over_limit_is_refused_before_the_route(client, valid_payload, small_limit):
    _register_and_login(client, valid_payload)
    oversized = b"x" * (1024 * 1024 + 200 * 1024)

    response = client.post(
        "/api/cv/import", files={"file": ("cv.docx", oversized, DOCX_CONTENT_TYPE)}
    )

    assert response.status_code == 413
    assert "1 Mo" in response.json()["message"]


def test_body_without_content_length_is_cut_off_when_it_exceeds_the_limit(client, valid_payload, small_limit):
    _register_and_login(client, valid_payload)
    boundary = "testboundary"

    def body():
        yield (
            "--{0}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"cv.docx\"\r\n"
            "Content-Type: {1}\r\n\r\n".format(boundary, DOCX_CONTENT_TYPE)
        ).encode()
        for _ in range(40):
            yield b"x" * (64 * 1024)
        yield "\r\n--{0}--\r\n".format(boundary).encode()

    response = client.post(
        "/api/cv/import",
        content=body(),
        headers={"Content-Type": "multipart/form-data; boundary={0}".format(boundary)},
    )

    assert response.status_code == 413
    assert "message" in response.json()


def test_regular_import_is_not_affected(client, valid_payload, monkeypatch):
    monkeypatch.setattr(settings, "CV_IMPORT_RATE_LIMIT_PER_MINUTE", 0)
    monkeypatch.setattr(settings, "CV_IMPORT_DEVICE_RATE_LIMIT_PER_MINUTE", 0)
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import", files={"file": ("cv.docx", _docx(), DOCX_CONTENT_TYPE)}
    )

    assert response.status_code == 200


def test_other_routes_are_not_limited(client):
    assert client.get("/api/health").status_code == 200
