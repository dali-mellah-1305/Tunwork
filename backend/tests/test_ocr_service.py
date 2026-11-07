"""Tests du contrat HTTP PaddleOCR et de sa normalisation (blocs reconstruits)."""

import base64
import io
import json
import threading

import fitz
import httpx
import pypdf
import pytest
from fastapi import UploadFile

from app.services import cv_import_service, ocr_service

NATIVE_TEXT = "Camille Moreau - Développeuse Python chez Acme depuis 2020"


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
    return {"engine": "PaddleOCR-VL-1.5", "version": version, "errorCode": 0, "pages": list(pages)}


def _pdf(*pages) -> bytes:
    """PDF reel : une chaine = page avec couche texte, None = page sans texte (part a l'OCR)."""
    document = fitz.open()
    for text in pages:
        page = document.new_page(width=595, height=842)
        if text:
            page.insert_text((55, 80), text, fontsize=11)
    data = document.tobytes()
    document.close()
    return data


def _ocr_document(text="Texte visuel reconnu", page_number=1):
    block = ocr_service.OcrBlock(block_id=f"p{page_number}:b01", order=1, label="text", text=text)
    return ocr_service.OcrDocument(
        engine="PaddleOCR-VL-1.5",
        version="1.5",
        raw_text=f"[p{page_number}:b01|label=text]\n{text}",
        pages=(ocr_service.OcrPage(page_number=page_number, blocks=(block,)),),
    )


def _ocr_raising(monkeypatch, error):
    monkeypatch.setattr(
        cv_import_service.ocr_service, "extract_document", lambda content, file_type: (_ for _ in ()).throw(error)
    )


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

    assert document.engine == "PaddleOCR-VL-1.5"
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


def test_mixed_pdf_keeps_native_pages_when_ocr_is_unavailable(monkeypatch):
    _ocr_raising(monkeypatch, ocr_service.OCRUnavailableError())

    extracted = cv_import_service._extract_pdf_document(_pdf(NATIVE_TEXT, None))

    assert "Camille Moreau" in extracted.raw_text
    assert extracted.raw_text.startswith("<!-- page:1 -->")
    assert any("couche texte" in warning for warning in extracted.warnings)


@pytest.mark.parametrize(
    "failure_type",
    [ocr_service.OCRBusyError, ocr_service.OCRTimeoutError],
)
def test_pdf_text_fallback_does_not_hide_busy_or_timeout(monkeypatch, failure_type):
    _ocr_raising(monkeypatch, failure_type())

    with pytest.raises(failure_type):
        cv_import_service._extract_pdf_document(_pdf(NATIVE_TEXT, None))


def test_unreadable_native_text_does_not_prevent_pdf_ocr(monkeypatch):
    def _broken_text_layer(self, *args, **kwargs):
        raise ValueError("couche texte exotique")

    monkeypatch.setattr(fitz.Page, "get_text", _broken_text_layer)
    monkeypatch.setattr(
        cv_import_service.ocr_service, "extract_document", lambda content, file_type: _ocr_document()
    )

    extracted = cv_import_service._extract_pdf_document(_pdf(NATIVE_TEXT))

    assert "Texte visuel reconnu" in extracted.raw_text
    assert extracted.ocr_document.pages[0].blocks[0].block_id == "p1:b01"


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


# --- Taxonomie d'erreurs (OCR-04) --------------------------------------------


def _png_bytes() -> bytes:
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (60, 40), "white").save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.mark.parametrize(
    "reason",
    ["too_many_pages", "page_too_large", "unreadable", "invalid_base64", "invalid_file_type"],
)
def test_runtime_422_is_a_typed_rejection_with_its_reason(monkeypatch, caplog, reason):
    body = {"detail": {"reason": reason, "message": "CONTENU-PRIVE-DU-CV"}}
    monkeypatch.setattr(
        ocr_service, "_client", _client_with(lambda request: httpx.Response(422, json=body))
    )

    # `tunwork` ne propage pas aux handlers racine une fois l'app importee :
    # on attache un handler directement pour que la verification soit reelle.
    import logging

    class _Collect(logging.Handler):
        def __init__(self):
            super().__init__(level=logging.DEBUG)
            self.lines = []

        def emit(self, record):
            self.lines.append(record.getMessage())

    collector = _Collect()
    ocr_logger = logging.getLogger("tunwork.ocr")
    ocr_logger.addHandler(collector)
    try:
        with pytest.raises(ocr_service.OCRRejectedError) as excinfo:
            ocr_service.extract_document(b"image", "image")
    finally:
        ocr_logger.removeHandler(collector)

    assert excinfo.value.reason == reason
    assert "CONTENU-PRIVE-DU-CV" not in str(excinfo.value)
    assert "CONTENU-PRIVE-DU-CV" not in " ".join(collector.lines)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(422, content=b"pas du json"),
        httpx.Response(422, json={"detail": "texte libre"}),
        httpx.Response(422, json={"detail": {"reason": "inconnue"}}),
        httpx.Response(413, content=b"proxy"),
    ],
)
def test_runtime_rejection_with_unknown_shape_has_reason_unknown(monkeypatch, response):
    monkeypatch.setattr(ocr_service, "_client", _client_with(lambda request: response))

    with pytest.raises(ocr_service.OCRRejectedError) as excinfo:
        ocr_service.extract_document(b"image", "image")

    assert excinfo.value.reason == "unknown"


@pytest.mark.parametrize(
    ("reason", "expected"),
    [
        ("too_many_pages", cv_import_service.TooManyPagesError),
        ("page_too_large", cv_import_service.DocumentTooLargeError),
        ("input_too_large", cv_import_service.FileTooLargeError),
        ("unreadable", cv_import_service.CorruptedFileError),
        ("invalid_base64", cv_import_service.CorruptedFileError),
        ("unknown", cv_import_service.OcrUnavailableError),
    ],
)
def test_rejection_reasons_map_to_business_errors(monkeypatch, reason, expected):
    def _reject(content, file_type):
        raise ocr_service.OCRRejectedError(reason)

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", _reject)
    upload = UploadFile(file=io.BytesIO(b""), filename="cv.png")

    with pytest.raises(expected):
        cv_import_service.extract_document(upload, _png_bytes())


def test_pdf_with_text_falls_back_when_runtime_execution_fails(monkeypatch):
    _ocr_raising(monkeypatch, ocr_service.OCRExecutionError())

    extracted = cv_import_service._extract_pdf_document(_pdf(NATIVE_TEXT, None))

    assert "Camille Moreau" in extracted.raw_text
    assert extracted.warnings


def test_pdf_without_text_still_fails_when_runtime_execution_fails(monkeypatch):
    _ocr_raising(monkeypatch, ocr_service.OCRExecutionError())

    with pytest.raises(ocr_service.OCRExecutionError):
        cv_import_service._extract_pdf_document(_pdf(None))


def test_pdf_rejection_by_runtime_does_not_trigger_the_text_fallback(monkeypatch):
    _ocr_raising(monkeypatch, ocr_service.OCRRejectedError("unreadable"))

    with pytest.raises(ocr_service.OCRRejectedError):
        cv_import_service._extract_pdf_document(_pdf(NATIVE_TEXT, None))


# --- Budget de temps (OCR-03) ------------------------------------------------


def test_read_timeout_scales_with_pages_and_is_capped(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "OCR_BASE_TIMEOUT_SECONDS", 100.0)
    monkeypatch.setattr(settings, "OCR_PER_PAGE_TIMEOUT_SECONDS", 50.0)
    monkeypatch.setattr(settings, "OCR_READ_TIMEOUT_SECONDS", 320.0)

    assert ocr_service.read_timeout_seconds(1) == 150.0
    assert ocr_service.read_timeout_seconds(3) == 250.0
    assert ocr_service.read_timeout_seconds(5) == 320.0  # plafonne
    assert ocr_service.read_timeout_seconds(0) == 150.0  # au moins une page


@pytest.mark.parametrize("pages", [1, 5])
def test_request_carries_page_based_timeout_and_runtime_deadline(monkeypatch, pages):
    from app.core.config import settings

    monkeypatch.setattr(settings, "OCR_BASE_TIMEOUT_SECONDS", 100.0)
    monkeypatch.setattr(settings, "OCR_PER_PAGE_TIMEOUT_SECONDS", 50.0)
    monkeypatch.setattr(settings, "OCR_READ_TIMEOUT_SECONDS", 1000.0)
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["read_timeout"] = request.extensions["timeout"]["read"]
        seen["payload"] = json.loads(request.content)
        return httpx.Response(200, json=_success())

    monkeypatch.setattr(ocr_service, "_client", _client_with(handler))
    with ocr_service.expected_pages(pages):
        ocr_service.extract_document(b"%PDF-1.4", "pdf")

    expected = 100.0 + 50.0 * pages
    assert seen["read_timeout"] == expected
    # Le runtime doit abandonner AVANT que le backend ne coupe la connexion.
    assert seen["payload"]["deadlineSeconds"] == expected - 10.0


def test_default_page_hint_is_one_page_and_is_restored(monkeypatch):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.extensions["timeout"]["read"])
        return httpx.Response(200, json=_success())

    monkeypatch.setattr(ocr_service, "_client", _client_with(handler))
    with ocr_service.expected_pages(4):
        pass
    ocr_service.extract_document(b"image", "image")

    assert seen == [ocr_service.read_timeout_seconds(1)]


def test_runtime_deadline_exceeded_is_a_timeout(monkeypatch):
    body = {"detail": {"reason": "deadline_exceeded", "message": "Delai de traitement depasse."}}
    monkeypatch.setattr(
        ocr_service, "_client", _client_with(lambda request: httpx.Response(504, json=body))
    )

    with pytest.raises(ocr_service.OCRTimeoutError):
        ocr_service.extract_document(b"image", "image")


# --- Secret partage (OCR-06) -------------------------------------------------


def test_shared_secret_is_sent_as_header_when_configured(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "OCR_SHARED_SECRET", "secret-de-test")
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["token"] = request.headers.get("x-ocr-token")
        return httpx.Response(200, json=_success())

    monkeypatch.setattr(ocr_service, "_client", _client_with(handler))
    ocr_service.extract_document(b"image", "image")

    assert seen["token"] == "secret-de-test"


def test_no_token_header_without_configured_secret(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "OCR_SHARED_SECRET", "")
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["headers"] = dict(request.headers)
        return httpx.Response(200, json=_success())

    monkeypatch.setattr(ocr_service, "_client", _client_with(handler))
    ocr_service.extract_document(b"image", "image")

    assert "x-ocr-token" not in seen["headers"]


def test_secret_is_never_logged_and_auth_refusal_is_typed(monkeypatch, caplog):
    from app.core.config import settings

    monkeypatch.setattr(settings, "OCR_SHARED_SECRET", "secret-de-test")
    monkeypatch.setattr(
        ocr_service, "_client", _client_with(lambda request: httpx.Response(401, json={"detail": "x"}))
    )

    import logging

    lines = []

    class _Collect(logging.Handler):
        def emit(self, record):
            lines.append(record.getMessage())

    collector = _Collect(level=logging.DEBUG)
    ocr_logger = logging.getLogger("tunwork.ocr")
    ocr_logger.addHandler(collector)
    try:
        with pytest.raises(ocr_service.OCRExecutionError):
            ocr_service.extract_document(b"image", "image")
    finally:
        ocr_logger.removeHandler(collector)

    assert any("auth_refused" in line for line in lines)
    assert "secret-de-test" not in " ".join(lines)


# --- Routage par page : texte natif d'abord, OCR seulement si necessaire ----


def test_native_pdf_never_calls_ocr(monkeypatch):
    def _fail_if_called(content, file_type):
        raise AssertionError("un PDF natif ne doit pas passer par l'OCR")

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", _fail_if_called)

    extracted = cv_import_service._extract_pdf_document(_pdf(NATIVE_TEXT, NATIVE_TEXT))

    assert extracted.ocr_document.engine == "PyMuPDF"
    assert [page.page_number for page in extracted.ocr_document.pages] == [1, 2]
    assert "[p2:b01|label=text]" in extracted.raw_text
    assert extracted.ocr_document.pages[0].blocks[0].coordinate_space == "pdf_points"


def test_only_pages_without_text_are_sent_to_ocr_and_renumbered(monkeypatch):
    sent = []

    def _fake_ocr(content, file_type):
        with fitz.open(stream=content, filetype="pdf") as subset:
            sent.append(subset.page_count)
        return _ocr_document("Page scannee reconnue")

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", _fake_ocr)

    extracted = cv_import_service._extract_pdf_document(_pdf(NATIVE_TEXT, None, NATIVE_TEXT))

    assert sent == [1]  # seule la page 2 (sans texte) part a l'OCR
    assert [page.page_number for page in extracted.ocr_document.pages] == [1, 2, 3]
    scanned = extracted.ocr_document.pages[1]
    assert scanned.blocks[0].block_id == "p2:b01"
    assert extracted.ocr_document.get_block("p2:b01").text == "Page scannee reconnue"
    assert extracted.raw_text.index("Page scannee") < extracted.raw_text.index("<!-- page:3 -->")


def test_native_pages_are_kept_when_ocr_returns_no_block(monkeypatch):
    empty = ocr_service.OcrDocument(engine="PaddleOCR-VL-1.5", version="1.5", raw_text="", pages=())
    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", lambda content, file_type: empty)

    extracted = cv_import_service._extract_pdf_document(_pdf(NATIVE_TEXT, None))

    assert "Camille Moreau" in extracted.raw_text
    assert [page.page_number for page in extracted.ocr_document.pages] == [1]


def test_two_column_native_pdf_is_read_column_by_column():
    """Une sidebar n'est jamais entrelacee ligne a ligne avec le corps du CV."""
    document = fitz.open()
    page = document.new_page(width=595, height=842)
    sidebar = ["CONTACT", "camille@example.test", "Tunis, Tunisie", "COMPETENCES", "Python, FastAPI", "MongoDB"]
    body = ["EXPERIENCE", "Developpeuse - Acme", "2020 - 2024", "FORMATION", "Master Informatique", "2019"]
    for index, (left, right) in enumerate(zip(sidebar, body)):
        page.insert_text((40, 80 + index * 22), left, fontsize=10)
        page.insert_text((260, 80 + index * 22), right, fontsize=10)
    content = document.tobytes()
    document.close()

    text = cv_import_service._extract_pdf_document(content).raw_text

    positions = [text.index(item) for item in sidebar + body]
    assert positions == sorted(positions)


def test_backend_page_limit_is_sent_to_the_runtime(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "OCR_MAX_PAGES", 3)
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["payload"] = json.loads(request.content)
        return httpx.Response(200, json=_success())

    monkeypatch.setattr(ocr_service, "_client", _client_with(handler))
    ocr_service.extract_document(b"%PDF-1.4", "pdf")

    assert seen["payload"]["maxPages"] == 3
