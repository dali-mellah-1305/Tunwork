"""Tests du contrat HTTP PaddleOCR et de sa normalisation (blocs reconstruits)."""

import base64
import io
import json
import threading

import httpx
import pypdf
import pytest
from fastapi import UploadFile

from app.services import cv_import_service, ocr_service


@pytest.fixture(autouse=True)
def _reset_ocr_client(monkeypatch):
    ocr_service.close_client()
    monkeypatch.setattr(ocr_service, "_inference_slots", threading.BoundedSemaphore(1))
    yield
    ocr_service.close_client()


def _client_with(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _line(text, bbox, confidence=0.9):
    return {"text": text, "confidence": confidence, "bbox": list(bbox)}


def _page(*lines, page_number=1, width=1200, height=1600):
    return {"pageNumber": page_number, "width": width, "height": height, "lines": list(lines)}


def _success(*pages, version="3.7.0"):
    return {"engine": "PaddleOCR", "version": version, "errorCode": 0, "pages": list(pages)}


def test_extract_image_sends_official_payload_and_reconstructs_blocks(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        payload = json.loads(request.content)
        seen["payload"] = payload
        return httpx.Response(
            200,
            json=_success(
                _page(
                    # Colonne de gauche (sidebar) : x dans [20,300].
                    _line("CONTACT", (20, 40, 150, 70), confidence=0.95),
                    _line("Camille Moreau", (20, 90, 300, 120), confidence=0.9),
                    _line("camille@example.fr", (20, 130, 300, 160), confidence=0.85),
                    _line("SKILLS", (20, 300, 150, 330), confidence=0.93),
                    # Colonne de droite : x dans [500,1100], loin de la premiere.
                    _line("EXPERIENCE", (500, 90, 700, 120), confidence=0.92),
                    _line("Développeuse chez Acme", (500, 180, 1100, 220), confidence=0.88),
                    _line("2022 - 2025", (500, 230, 750, 260), confidence=0.9),
                )
            ),
        )

    monkeypatch.setattr(ocr_service, "_client", _client_with(handler))
    document = ocr_service.extract_document(b"image-binaire", "image")

    assert seen["path"] == "/ocr"
    assert base64.b64decode(seen["payload"]["file"]) == b"image-binaire"
    assert seen["payload"]["fileType"] == ocr_service.IMAGE_FILE_TYPE
    assert seen["payload"]["correctOrientation"] is True

    assert document.engine == "PaddleOCR"
    assert document.version == "3.7.0"
    assert len(document.pages) == 1
    page = document.pages[0]
    assert (page.page_number, page.width, page.height) == (1, 1200, 1600)

    # La colonne de gauche (sidebar) est lue integralement avant la colonne de
    # droite : un tri naif par seule position verticale entrelacerait les deux.
    # Les titres de section (CONTACT, SKILLS, EXPERIENCE) restent isoles de
    # leur contenu.
    assert [block.text for block in page.blocks] == [
        "CONTACT",
        "Camille Moreau\ncamille@example.fr",
        "SKILLS",
        "EXPERIENCE",
        "Développeuse chez Acme\n2022 - 2025",
    ]
    assert [block.block_id for block in page.blocks] == [
        "p1:b01", "p1:b02", "p1:b03", "p1:b04", "p1:b05",
    ]

    contact_details_block = document.get_block("p1:b02")
    assert contact_details_block is not None
    assert contact_details_block.bbox == (20.0, 90.0, 300.0, 160.0)
    assert contact_details_block.ocr_confidence == pytest.approx((0.9 + 0.85) / 2)
    # PaddleOCR ne fait aucune detection de mise en page dediee.
    assert contact_details_block.layout_confidence is None
    assert contact_details_block.label == "text"

    contact_heading = document.get_block("p1:b01")
    assert contact_heading.label == "heading"
    assert contact_heading.ocr_confidence == pytest.approx(0.95)

    skills_block = document.get_block("p1:b03")
    assert skills_block.label == "heading"

    assert document.raw_text.startswith("<!-- page:1 -->\n[p1:b01|label=heading]")
    assert "Développeuse chez Acme" in document.raw_text


def test_extract_multipage_pdf_preserves_page_and_block_order(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        seen.update(payload)
        return httpx.Response(
            200,
            json=_success(
                _page(_line("CV Français", (10, 10, 500, 40)), page_number=1),
                _page(_line("Formation", (10, 10, 500, 40)), page_number=2),
            ),
        )

    monkeypatch.setattr(ocr_service, "_client", _client_with(handler))
    document = ocr_service.extract_document(b"%PDF-factice", "pdf")

    assert seen["fileType"] == ocr_service.PDF_FILE_TYPE
    assert [page.page_number for page in document.pages] == [1, 2]
    assert document.pages[0].blocks[0].text == "CV Français"
    assert document.pages[1].blocks[0].block_id == "p2:b01"
    assert "\n\n---\n\n<!-- page:2 -->" in document.raw_text


def test_empty_pages_return_an_empty_document(monkeypatch):
    monkeypatch.setattr(
        ocr_service,
        "_client",
        _client_with(lambda request: httpx.Response(200, json=_success())),
    )

    document = ocr_service.extract_document(b"image", "image")

    assert document.pages == ()
    assert document.raw_text == ""


def test_service_result_over_page_limit_is_rejected(monkeypatch):
    pages = [
        _page(_line(f"Page {index}", (10, 10, 500, 40)), page_number=index)
        for index in range(1, ocr_service.settings.OCR_MAX_PAGES + 2)
    ]
    monkeypatch.setattr(
        ocr_service,
        "_client",
        _client_with(lambda request: httpx.Response(200, json=_success(*pages))),
    )

    with pytest.raises(ocr_service.OCRExecutionError, match="trop de pages"):
        ocr_service.extract_document(b"%PDF-factice", "pdf")


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {"errorCode": 0, "pages": "invalide"},
        {"errorCode": 0, "pages": [{"pageNumber": 1, "lines": "invalide"}]},
        {"errorCode": 500, "errorMsg": "ne doit pas etre expose"},
    ],
)
def test_malformed_or_failed_service_responses_are_rejected(monkeypatch, payload):
    monkeypatch.setattr(
        ocr_service,
        "_client",
        _client_with(lambda request: httpx.Response(200, json=payload)),
    )

    with pytest.raises(ocr_service.OCRExecutionError):
        ocr_service.extract_document(b"image", "image")


def test_empty_http_response_is_rejected(monkeypatch):
    monkeypatch.setattr(
        ocr_service,
        "_client",
        _client_with(lambda request: httpx.Response(200, content=b"")),
    )

    with pytest.raises(ocr_service.OCRExecutionError, match="illisible"):
        ocr_service.extract_document(b"image", "image")


@pytest.mark.parametrize(
    ("status_code", "error_type"),
    [
        (429, ocr_service.OCRBusyError),
        (503, ocr_service.OCRUnavailableError),
        (504, ocr_service.OCRTimeoutError),
    ],
)
def test_service_http_failures_are_typed(monkeypatch, status_code, error_type):
    monkeypatch.setattr(
        ocr_service,
        "_client",
        _client_with(lambda request: httpx.Response(status_code, content=b"private")),
    )

    with pytest.raises(error_type):
        ocr_service.extract_document(b"image", "image")


def test_timeout_is_typed_and_does_not_leak_response_data(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("contenu confidentiel", request=request)

    monkeypatch.setattr(ocr_service, "_client", _client_with(handler))

    with pytest.raises(ocr_service.OCRTimeoutError, match="delai"):
        ocr_service.extract_document(b"donnees-privees", "image")


def test_network_failure_is_typed_as_unavailable(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connexion impossible", request=request)

    monkeypatch.setattr(ocr_service, "_client", _client_with(handler))

    with pytest.raises(ocr_service.OCRUnavailableError):
        ocr_service.extract_document(b"image", "image")


def test_second_concurrent_inference_is_rejected_without_http_call(monkeypatch):
    calls = []
    monkeypatch.setattr(
        ocr_service,
        "_client",
        _client_with(lambda request: calls.append(request) or httpx.Response(200, json=_success())),
    )
    assert ocr_service._inference_slots.acquire(blocking=False)
    try:
        with pytest.raises(ocr_service.OCRBusyError):
            ocr_service.extract_document(b"image", "image")
    finally:
        ocr_service._inference_slots.release()
    assert calls == []


def test_pdf_with_text_falls_back_to_pypdf_when_ocr_fails(monkeypatch):
    class _Page:
        def extract_text(self):
            return "Camille Moreau\nDéveloppeuse"

    class _Reader:
        pages = [_Page()]

    monkeypatch.setattr(cv_import_service.pypdf, "PdfReader", lambda stream: _Reader())
    monkeypatch.setattr(
        cv_import_service.ocr_service,
        "extract_document",
        lambda content, file_type: (_ for _ in ()).throw(ocr_service.OCRUnavailableError()),
    )

    extracted = cv_import_service._extract_pdf_document(b"%PDF-factice")

    assert extracted.raw_text.startswith("Camille Moreau")
    assert extracted.ocr_document is None
    assert extracted.warnings


@pytest.mark.parametrize(
    "failure_type",
    [ocr_service.OCRBusyError, ocr_service.OCRTimeoutError],
)
def test_pdf_text_fallback_does_not_hide_busy_or_timeout(monkeypatch, failure_type):
    class _Page:
        def extract_text(self):
            return "Camille Moreau\nDéveloppeuse"

    class _Reader:
        pages = [_Page()]

    monkeypatch.setattr(cv_import_service.pypdf, "PdfReader", lambda stream: _Reader())
    monkeypatch.setattr(
        cv_import_service.ocr_service,
        "extract_document",
        lambda content, file_type: (_ for _ in ()).throw(failure_type()),
    )

    with pytest.raises(failure_type):
        cv_import_service._extract_pdf_document(b"%PDF-factice")


def test_unreadable_native_text_does_not_prevent_pdf_ocr(monkeypatch):
    class _Page:
        def extract_text(self):
            raise ValueError("couche texte exotique")

    class _Reader:
        pages = [_Page()]

    block = ocr_service.OcrBlock(
        block_id="p1:b01", order=1, label="text", text="Texte visuel reconnu"
    )
    ocr_document = ocr_service.OcrDocument(
        engine="PaddleOCR",
        version="3.7.0",
        raw_text="[p1:b01|label=text]\nTexte visuel reconnu",
        pages=(ocr_service.OcrPage(page_number=1, blocks=(block,)),),
    )
    monkeypatch.setattr(cv_import_service.pypdf, "PdfReader", lambda stream: _Reader())
    monkeypatch.setattr(
        cv_import_service.ocr_service,
        "extract_document",
        lambda content, file_type: ocr_document,
    )

    extracted = cv_import_service._extract_pdf_document(b"%PDF-factice")

    assert extracted.ocr_document is ocr_document
    assert "Texte visuel reconnu" in extracted.raw_text


def test_pdf_page_limit_is_checked_before_calling_ocr(monkeypatch):
    writer = pypdf.PdfWriter()
    for _ in range(ocr_service.settings.OCR_MAX_PAGES + 1):
        writer.add_blank_page(width=595, height=842)
    stream = io.BytesIO()
    writer.write(stream)
    called = False

    def fail_if_called(content, file_type):
        nonlocal called
        called = True

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", fail_if_called)
    upload = UploadFile(filename="cv.pdf", file=io.BytesIO(stream.getvalue()))
    upload.headers = {"content-type": "application/pdf"}

    with pytest.raises(cv_import_service.TooManyPagesError):
        cv_import_service.extract_document(upload, stream.getvalue())
    assert called is False
