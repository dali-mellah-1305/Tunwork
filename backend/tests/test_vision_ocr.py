"""OCR par vision Gemini (services/vision_ocr.py) : moteur principal et repli sur le runtime local.

Aucun appel reseau : le client Gemini est simule au niveau du SDK, comme dans test_ai.py.
"""

import base64
import io
import json
from pathlib import Path
from types import SimpleNamespace

import fitz
import httpx
import openai
import pytest
from docx import Document
from fastapi import UploadFile
from PIL import Image

from app.core.config import settings
from app.services import cv_import_jobs, cv_import_service, ocr_service, pipeline_timing
from app.services.ai import service as ai_service

FIXTURES = Path(__file__).parent / "fixtures" / "cv_formats"
_REQUEST = httpx.Request("POST", "https://example.test/chat/completions")
_TWO_BLOCKS = {"blocks": [{"label": "heading", "text": "EXPERIENCE"}, {"label": "text", "text": "Developpeuse\nAcme"}]}


class _FakeGemini:
    """Double du client OpenAI : `answer(kwargs)` renvoie le JSON de reponse, ou une exception a lever."""

    def __init__(self, answer):
        self.calls = []
        client = self

        class _Completions:
            def create(self, **kwargs):
                client.calls.append(kwargs)
                outcome = answer(kwargs)
                if isinstance(outcome, Exception):
                    raise outcome
                message = SimpleNamespace(content=outcome)
                return SimpleNamespace(
                    choices=[SimpleNamespace(message=message, finish_reason="stop")],
                    usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
                )

        self.chat = SimpleNamespace(completions=_Completions())

    def sent_jpeg(self, call_index=0) -> bytes:
        parts = self.calls[call_index]["messages"][1]["content"]
        url = next(part["image_url"]["url"] for part in parts if part["type"] == "image_url")
        assert url.startswith("data:image/jpeg;base64,")
        return base64.b64decode(url.split(",", 1)[1])


@pytest.fixture
def gemini(monkeypatch):
    """Active la vision avec un client simule, et interdit l'OCR local tant qu'un test ne l'autorise pas."""
    monkeypatch.setattr(settings, "OCR_VISION_ENABLED", True)
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODELS", "")

    def _install(answer):
        client = _FakeGemini(answer)
        monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: (client,))
        return client

    def _local_ocr_must_not_run(content, file_type):
        raise AssertionError("le runtime local ne doit pas etre appele")

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", _local_ocr_must_not_run)
    return _install


@pytest.fixture
def local_ocr(monkeypatch):
    calls = []

    def _fake(content, file_type):
        calls.append(file_type)
        block = ocr_service.OcrBlock(block_id="p1:b01", order=1, label="text", text="Texte du moteur local")
        page = ocr_service.OcrPage(page_number=1, blocks=(block,))
        return ocr_service.OcrDocument(
            engine="PaddleOCR PP-OCRv5", version="v5", raw_text=ocr_service.document_markdown((page,)), pages=(page,)
        )

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", _fake)
    return calls


def _upload(name):
    return UploadFile(file=io.BytesIO(b""), filename=name)


def _extract(name):
    return cv_import_service.extract_document(_upload(name), (FIXTURES / name).read_bytes())


# --- Moteur principal ----------------------------------------------------------


@pytest.mark.parametrize("name", ["cv_photo.jpg", "cv_scan.jpeg", "cv_capture.png", "cv_dense.png"])
def test_image_is_read_by_vision_without_calling_the_local_engine(gemini, name):
    client = gemini(lambda kwargs: json.dumps(_TWO_BLOCKS))

    extracted = _extract(name)

    assert extracted.ocr_document.engine == "Gemini Vision"
    assert extracted.ocr_document.version == settings.GEMINI_MODEL
    assert "[p1:b01|label=heading]\nEXPERIENCE" in extracted.raw_text
    assert "[p1:b02|label=text]\nDeveloppeuse\nAcme" in extracted.raw_text
    assert len(client.calls) == 1
    call = client.calls[0]
    assert call["temperature"] == 0
    assert call["response_format"]["json_schema"]["name"] == "cv_ocr"
    assert call["timeout"] <= settings.OCR_VISION_TIMEOUT_SECONDS
    assert max(Image.open(io.BytesIO(client.sent_jpeg())).size) <= 2400


def test_scanned_pdf_sends_one_request_per_page_and_keeps_page_order(gemini):
    client = gemini(lambda kwargs: json.dumps(_TWO_BLOCKS))

    document = _extract("cv_scanne.pdf").ocr_document

    assert len(client.calls) == 2
    assert [page.page_number for page in document.pages] == [1, 2]
    assert document.get_block("p2:b02").text == "Developpeuse\nAcme"


def test_mixed_pdf_only_sends_its_image_page_and_renumbers_it(gemini):
    client = gemini(lambda kwargs: json.dumps(_TWO_BLOCKS))

    document = _extract("cv_mixte.pdf").ocr_document

    assert len(client.calls) == 1  # la page 1 a une couche texte : jamais envoyee
    assert [page.page_number for page in document.pages] == [1, 2]
    assert document.get_block("p2:b01").text == "EXPERIENCE"
    assert "YASMINE BEN SALAH" in document.raw_text  # texte natif de la page 1 conserve


def test_native_formats_never_reach_vision(gemini):
    client = gemini(lambda kwargs: json.dumps(_TWO_BLOCKS))

    for name in ("cv_natif_2col.pdf", "cv_word.docx", "cv_word.doc"):
        assert "Société Exemple Tech" in _extract(name).raw_text

    assert client.calls == []


def test_exif_metadata_is_not_sent_to_the_provider(gemini):
    client = gemini(lambda kwargs: json.dumps(_TWO_BLOCKS))
    exif = Image.Exif()
    exif[0x010F] = "Telephone-Exemple"
    buffer = io.BytesIO()
    Image.new("RGB", (300, 400), "white").save(buffer, "JPEG", exif=exif)

    cv_import_service.extract_document(_upload("cv.jpg"), buffer.getvalue())

    assert not dict(Image.open(io.BytesIO(client.sent_jpeg())).getexif())


def test_transparent_png_is_flattened_on_white_not_black(gemini):
    client = gemini(lambda kwargs: json.dumps(_TWO_BLOCKS))
    buffer = io.BytesIO()
    Image.new("RGBA", (300, 400), (0, 0, 0, 0)).save(buffer, "PNG")

    cv_import_service.extract_document(_upload("cv.png"), buffer.getvalue())

    assert min(Image.open(io.BytesIO(client.sent_jpeg())).convert("RGB").getpixel((5, 5))) > 240


def test_vision_stays_within_the_pipeline_budget(gemini):
    client = gemini(lambda kwargs: json.dumps(_TWO_BLOCKS))

    with pipeline_timing.track(10.0) as timings:
        _extract("cv_photo.jpg")

    assert client.calls[0]["timeout"] <= 10.0
    assert "ocr" in timings.stages and "preprocess" in timings.stages


# --- Repli sur le moteur local -----------------------------------------------


@pytest.mark.parametrize(
    "answer",
    [
        openai.InternalServerError("surcharge", response=httpx.Response(503, request=_REQUEST), body=None),
        openai.RateLimitError("quota", response=httpx.Response(429, request=_REQUEST), body=None),
        openai.APITimeoutError(request=_REQUEST),
        "pas du json",
        json.dumps({"autre": []}),
        json.dumps({"blocks": []}),  # rien de lu sur une page : deuxieme avis du moteur local
    ],
    ids=["503", "429", "timeout", "non_json", "sans_blocs", "vide"],
)
def test_vision_failure_falls_back_to_the_local_engine(gemini, local_ocr, answer):
    gemini(lambda kwargs: answer)

    extracted = _extract("cv_photo.jpg")

    assert local_ocr == ["image"]
    assert extracted.ocr_document.engine == "PaddleOCR PP-OCRv5"
    assert "Texte du moteur local" in extracted.raw_text


def test_one_failed_page_sends_the_whole_document_to_the_local_engine(gemini, local_ocr):
    answers = iter([json.dumps(_TWO_BLOCKS), "pas du json"])
    gemini(lambda kwargs: next(answers))

    assert "Texte du moteur local" in _extract("cv_scanne.pdf").raw_text
    assert local_ocr == ["pdf"]


def test_disabled_flag_uses_the_local_engine_only(gemini, local_ocr, monkeypatch):
    client = gemini(lambda kwargs: json.dumps(_TWO_BLOCKS))
    monkeypatch.setattr(settings, "OCR_VISION_ENABLED", False)

    _extract("cv_photo.jpg")

    assert client.calls == []
    assert local_ocr == ["image"]


def test_without_any_gemini_key_the_local_engine_is_used(local_ocr, monkeypatch):
    monkeypatch.setattr(settings, "OCR_VISION_ENABLED", True)

    _extract("cv_photo.jpg")

    assert local_ocr == ["image"]


def test_unrenderable_document_is_a_vision_error_without_any_provider_call(gemini):
    client = gemini(lambda kwargs: json.dumps(_TWO_BLOCKS))
    from app.services import vision_ocr

    with pytest.raises(vision_ocr.VisionOcrError):
        vision_ocr.extract_document(b"pas une image", "image")

    assert client.calls == []


# --- Parcours complet : job, suivi des tokens -----------------------------------


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def test_job_reads_a_scan_by_vision_then_structures_it_and_tracks_tokens(
    client, valid_payload, gemini, monkeypatch, db_session
):
    monkeypatch.setattr(cv_import_jobs, "submit", lambda function, *args: function(*args))

    def _answer(kwargs):
        if kwargs["response_format"]["json_schema"]["name"] == "cv_ocr":
            return json.dumps(_TWO_BLOCKS)
        return json.dumps({
            "experiences": [{"job_title": "Developpeuse", "company": "Acme"}],
            "field_evidence": {
                "$.experiences[0].job_title": {"block_id": "p1:b02", "interpretation_confidence": 0.95},
                "$.experiences[0].company": {"block_id": "p2:b02", "interpretation_confidence": 0.95},
            },
        })

    fake = gemini(_answer)
    _register_and_login(client, valid_payload)

    path = FIXTURES / "cv_scanne.pdf"
    job_id = client.post(
        "/api/cv/import/jobs", files={"file": (path.name, path.read_bytes(), "application/pdf")}
    ).json()["job_id"]
    body = client.get(f"/api/cv/import/jobs/{job_id}").json()

    assert body["status"] == "done", body.get("error")
    result = body["result"]
    assert result["ai_structured"] is True
    assert result["experiences"][0]["company"] == "Acme"
    # La provenance reste verifiee sur les blocs de la transcription.
    assert result["field_evidence"]["$.experiences[0].company"]["page"] == 2
    assert len(fake.calls) == 3  # 2 pages + 1 structuration
    features = sorted(doc["feature"] for doc in db_session.ai_usage.find({}))
    assert features == ["import_ocr", "import_ocr", "import_parse"]
    # Le budget de generations n'est compte qu'une fois, pour la structuration.
    assert db_session.ai_generation_attempts.count_documents({}) == 1


# --- DOCX : zones de texte et images collees ------------------------------------


_TEXTBOX_RUN = (
    '<w:r xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
    'xmlns:v="urn:schemas-microsoft-com:vml" '
    'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
    "<mc:AlternateContent><mc:Choice Requires=\"wps\"><wps:txbx><w:txbxContent>"
    "<w:p><w:r><w:t>camille@example.com</w:t></w:r></w:p>"
    "</w:txbxContent></wps:txbx></mc:Choice>"
    "<mc:Fallback><v:textbox><w:txbxContent>"
    "<w:p><w:r><w:t>camille@example.com</w:t></w:r></w:p>"
    "</w:txbxContent></v:textbox></mc:Fallback></mc:AlternateContent></w:r>"
)


def _docx_bytes(document) -> bytes:
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_docx_text_boxes_are_extracted_once():
    from docx.oxml import parse_xml

    document = Document()
    paragraph = document.add_paragraph("Camille Moreau")
    paragraph._p.append(parse_xml(_TEXTBOX_RUN))

    text = cv_import_service.extract_document(_upload("cv.docx"), _docx_bytes(document)).raw_text

    assert text.count("camille@example.com") == 1
    assert "Camille Moreau" in text


def test_docx_made_of_pasted_images_goes_through_ocr(local_ocr):
    document = Document()
    document.add_picture(str(FIXTURES / "cv_capture.png"))
    logo = io.BytesIO()
    Image.new("RGB", (120, 60), "white").save(logo, "PNG")
    document.add_picture(logo)

    extracted = cv_import_service.extract_document(_upload("cv.docx"), _docx_bytes(document))

    assert local_ocr == ["pdf"]
    assert "Texte du moteur local" in extracted.raw_text


def test_docx_images_pdf_excludes_small_pictures():
    document = Document()
    document.add_picture(str(FIXTURES / "cv_capture.png"))
    logo = io.BytesIO()
    Image.new("RGB", (120, 60), "white").save(logo, "PNG")
    document.add_picture(logo)

    data = cv_import_service._docx_images_as_pdf(_docx_bytes(document))

    with fitz.open(stream=data, filetype="pdf") as pdf:
        assert pdf.page_count == 1


def test_docx_with_text_and_a_photo_does_not_call_ocr(monkeypatch):
    def _must_not_run(content, file_type):
        raise AssertionError("un DOCX avec du texte ne doit pas passer par l'OCR")

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", _must_not_run)
    document = Document()
    document.add_paragraph("Camille Moreau, developpeuse Python chez Acme depuis 2020 a Tunis")
    document.add_picture(str(FIXTURES / "cv_capture.png"))

    text = cv_import_service.extract_document(_upload("cv.docx"), _docx_bytes(document)).raw_text

    assert "Camille Moreau" in text
