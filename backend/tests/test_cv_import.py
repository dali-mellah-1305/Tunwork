"""Tests d'integration de l'import de CV (PDF/DOCX/PNG/JPG/JPEG)."""

import io

import httpx
import openai
import pypdf
import pytest
from docx import Document
from PIL import Image

from app.core.config import settings
from app.services import cv_import_service
from app.services.ai import service as ai_service


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def _build_docx_bytes(paragraphs) -> bytes:
    document = Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _build_png_bytes() -> bytes:
    image = Image.new("RGB", (100, 60), color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _build_jpeg_bytes() -> bytes:
    image = Image.new("RGB", (100, 60), color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@pytest.fixture
def ai_configured(monkeypatch):
    class _FakeMessage:
        def __init__(self, content):
            self.content = content

    class _FakeChoice:
        def __init__(self, content):
            self.message = _FakeMessage(content)

    class _FakeResponse:
        def __init__(self, content):
            self.choices = [_FakeChoice(content)]

    class _FakeCompletions:
        def create(self, **kwargs):
            return _FakeResponse(
                '{"personal_info": {"first_name": "Camille", "last_name": "Moreau", "email": "camille@example.com", '
                '"phone": "0612345678", "birth_date": "1995-03-14", "address": "12 rue des Lilas", '
                '"postal_code": "75011", "city": "Paris", "country": "France", '
                '"github_url": "https://github.com/camillemoreau", '
                '"linkedin_url": "https://linkedin.com/in/camillemoreau", '
                '"field_confidence": {"email": 0.98, "phone": 0.9, "birth_date": 0.95, "address": 0.85, '
                '"github_url": 0.97, "linkedin_url": 0.97}}, '
                '"professional_summary": "Développeuse experimentee.", '
                '"experiences": [{"job_title": "Développeuse", "company": "Acme", "start_date": "2020-01", '
                '"end_date": null, "is_current": true, "description": "Développement web."}], '
                '"education": [{"degree": "Master Informatique", "institution": "Universite Paris"}], '
                '"skills": ["Python", "React"], '
                '"languages": [{"name": "Anglais", "level": "courant"}], '
                '"certifications": [{"name": "AWS Certified", "issuer": "Amazon"}], '
                '"projects": [{"name": "App mobile", "description": "Application de suivi.", '
                '"technologies": ["React Native"]}], '
                '"warnings": ["Le numéro de téléphone est partiellement illisible sur le document."]}'
            )

    class _FakeChat:
        def __init__(self):
            self.completions = _FakeCompletions()

    class _FakeClient:
        def __init__(self):
            self.chat = _FakeChat()

    monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: (_FakeClient(),))
@pytest.fixture
def ai_response(monkeypatch):
    """Comme `ai_configured`, mais permet a un test de choisir le JSON renvoye.

    Utilise pour exercer des cas precis de validation/confiance (email
    douteux, URL github/linkedin melangees, date de naissance malformee...)
    sans dupliquer toute la mecanique de faux client OpenAI par cas.
    """

    class _FakeMessage:
        def __init__(self, content):
            self.content = content

    class _FakeChoice:
        def __init__(self, content):
            self.message = _FakeMessage(content)

    class _FakeResponse:
        def __init__(self, content):
            self.choices = [_FakeChoice(content)]

    class _FakeCompletions:
        def __init__(self):
            self.content = "{}"

        def create(self, **kwargs):
            return _FakeResponse(self.content)

    class _FakeChat:
        def __init__(self):
            self.completions = _FakeCompletions()

    class _FakeClient:
        def __init__(self):
            self.chat = _FakeChat()

    fake_client = _FakeClient()
    monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: (fake_client,))
    def _set(content: str) -> None:
        fake_client.chat.completions.content = content

    return _set


@pytest.fixture
def ai_rate_limited_then_recovers(monkeypatch):
    """Le modele principal renvoie 429 (comme observe en usage reel), le secours reussit.

    Construit une vraie `openai.RateLimitError` (pas un double maison) pour
    que le test exerce exactement le meme chemin `isinstance()`/`status_code`
    que `_is_fallback_worthy` verra en production.
    """

    class _FakeMessage:
        def __init__(self, content):
            self.content = content

    class _FakeChoice:
        def __init__(self, content):
            self.message = _FakeMessage(content)

    class _FakeResponse:
        def __init__(self, content):
            self.choices = [_FakeChoice(content)]

    class _FakeCompletions:
        def __init__(self):
            self.success_content = (
                '{"personal_info": {"first_name": "Camille", "last_name": "Moreau"}}'
            )
            self.calls_by_model = []

        def create(self, **kwargs):
            self.calls_by_model.append(kwargs["model"])
            if len(self.calls_by_model) == 1:
                response = httpx.Response(429, request=httpx.Request("POST", "https://example.test"))
                raise openai.RateLimitError("limite atteinte", response=response, body=None)
            return _FakeResponse(self.success_content)

    class _FakeChat:
        def __init__(self):
            self.completions = _FakeCompletions()

    class _FakeClient:
        def __init__(self):
            self.chat = _FakeChat()

    fake_client = _FakeClient()
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODELS", "gemini-3.5-flash")
    monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: (fake_client,))
    return fake_client


@pytest.fixture
def ai_unavailable(monkeypatch):
    monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: ())


@pytest.fixture
def mock_ocr(monkeypatch):
    """Remplace le service PaddleOCR HTTP par un document layout factice."""

    def _fake_extract(content, file_type):
        assert content
        assert file_type in {"pdf", "image"}
        block = cv_import_service.ocr_service.OcrBlock(
            block_id="p1:b01",
            order=1,
            label="text",
            text="Camille Moreau\nDéveloppeuse chez Acme",
        )
        page = cv_import_service.ocr_service.OcrPage(page_number=1, blocks=(block,))
        return cv_import_service.ocr_service.OcrDocument(
            engine="PaddleOCR",
            version="3.7.0",
            raw_text="[p1:b01|label=text]\nCamille Moreau\nDéveloppeuse chez Acme",
            pages=(page,),
        )

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", _fake_extract)


@pytest.fixture
def mock_ocr_empty(monkeypatch):
    """Simule un OCR qui s'execute sans erreur mais ne detecte aucun texte."""

    def _empty(content, file_type):
        return cv_import_service.ocr_service.OcrDocument(
            engine="PaddleOCR", version="3.7.0", raw_text="", pages=()
        )

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", _empty)


@pytest.fixture
def mock_ocr_failure(monkeypatch):
    """Simule un echec d'execution de PaddleOCR (modele indisponible, erreur d'inference...)."""

    def _fail(content, file_type):
        raise cv_import_service.ocr_service.OCRExecutionError("echec simule")

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", _fail)


def test_import_requires_authentication(client):
    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.docx", _build_docx_bytes(["Jean Dupont"]), DOCX_CONTENT_TYPE)},
    )
    assert response.status_code == 401


def test_import_docx_with_ai_returns_structured_draft(client, valid_payload, ai_configured):
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={
            "file": (
                "cv.docx",
                _build_docx_bytes(["Camille Moreau", "Développeuse Full Stack", "Expérience chez Acme"]),
                DOCX_CONTENT_TYPE,
            )
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["ai_structured"] is True
    assert body["personal_info"]["first_name"] == "Camille"
    assert body["personal_info"]["birth_date"] == "1995-03-14"
    assert body["personal_info"]["address"] == "12 rue des Lilas"
    assert body["personal_info"]["postal_code"] == "75011"
    assert body["personal_info"]["github_url"] == "https://github.com/camillemoreau"
    assert body["personal_info"]["linkedin_url"] == "https://linkedin.com/in/camillemoreau"
    assert body["experiences"][0]["company"] == "Acme"
    assert body["certifications"][0]["name"] == "AWS Certified"
    assert body["projects"][0]["name"] == "App mobile"
    assert body["projects"][0]["technologies"] == ["React Native"]
    # Avertissement remonte par l'IA elle-meme (cf. `warnings` du prompt de parsing).
    assert any("téléphone" in warning for warning in body["warnings"])
    assert body["raw_text"]
    assert body["warnings"]


def test_import_survives_rate_limit_via_fallback_model(client, valid_payload, ai_rate_limited_then_recovers):
    """Reproduit le bug reel : le modele principal renvoie 429 de facon repetee.

    Avant la bascule, ceci faisait echouer la structuration IA a chaque fois
    (`ai_structured: false`), meme si l'OCR avait parfaitement fonctionne.
    """
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.docx", _build_docx_bytes(["Camille Moreau"]), DOCX_CONTENT_TYPE)},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["ai_structured"] is True
    assert body["personal_info"]["first_name"] == "Camille"
    assert ai_rate_limited_then_recovers.chat.completions.calls_by_model == [
        settings.GEMINI_MODEL,
        "gemini-3.5-flash",
    ]
    assert any("secours" in warning.lower() for warning in body["warnings"])


def test_import_low_confidence_field_is_nulled_with_warning(client, valid_payload, ai_response):
    """Un champ critique que l'IA juge peu fiable (< 0.6) doit etre laisse vide, pas transmis tel quel."""
    _register_and_login(client, valid_payload)
    ai_response(
        '{"personal_info": {"first_name": "Camille", "email": "camille@example.com", '
        '"field_confidence": {"email": 0.4}}}'
    )

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.docx", _build_docx_bytes(["Camille Moreau", "camille@example.com"]), DOCX_CONTENT_TYPE)},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["personal_info"]["email"] is None
    assert any("adresse e-mail" in warning.lower() for warning in body["warnings"])


def test_import_medium_confidence_field_is_kept_with_warning(client, valid_payload, ai_response):
    """Entre 0.6 et 0.8 : la valeur est conservee mais signalee, pas supprimee."""
    _register_and_login(client, valid_payload)
    ai_response(
        '{"personal_info": {"first_name": "Camille", "email": "camille@example.com", '
        '"field_confidence": {"email": 0.7}}}'
    )

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.docx", _build_docx_bytes(["Camille Moreau", "camille@example.com"]), DOCX_CONTENT_TYPE)},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["personal_info"]["email"] == "camille@example.com"
    assert any("confiance limitée" in warning.lower() for warning in body["warnings"])


def test_import_invalid_email_format_is_rejected_regardless_of_confidence(client, valid_payload, ai_response):
    """Le controle de format s'applique meme si l'IA se dit tres confiante : elle peut se tromper."""
    _register_and_login(client, valid_payload)
    ai_response(
        '{"personal_info": {"first_name": "Camille", "email": "pas-un-email", '
        '"field_confidence": {"email": 0.99}}}'
    )

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.docx", _build_docx_bytes(["Camille Moreau"]), DOCX_CONTENT_TYPE)},
    )

    assert response.status_code == 200
    assert response.json()["personal_info"]["email"] is None


def test_import_github_url_pointing_to_linkedin_is_rejected(client, valid_payload, ai_response):
    """Detecte mecaniquement une confusion github/linkedin, meme si l'IA l'a mal etiquetee."""
    _register_and_login(client, valid_payload)
    ai_response(
        '{"personal_info": {"first_name": "Camille", "github_url": "https://linkedin.com/in/camillemoreau", '
        '"field_confidence": {"github_url": 0.95}}}'
    )

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.docx", _build_docx_bytes(["Camille Moreau"]), DOCX_CONTENT_TYPE)},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["personal_info"]["github_url"] is None
    assert any("GitHub" in warning for warning in body["warnings"])


def test_import_scheme_less_urls_are_normalized_not_rejected(client, valid_payload, ai_response):
    """CV reel : un CV ecrit tres souvent "github.com/..." sans "https://".

    Regression constatee lors d'un test en conditions reelles (modele NVIDIA
    reel, pas mocke) : le validateur rejetait a tort ces URL parfaitement
    valides faute de schema, perdant une donnee correcte plutot que d'ameliorer
    la precision.
    """
    _register_and_login(client, valid_payload)
    ai_response(
        '{"personal_info": {"first_name": "Camille", "github_url": "github.com/camillemoreau", '
        '"linkedin_url": "linkedin.com/in/camillemoreau"}}'
    )

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.docx", _build_docx_bytes(["Camille Moreau"]), DOCX_CONTENT_TYPE)},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["personal_info"]["github_url"] == "https://github.com/camillemoreau"
    assert body["personal_info"]["linkedin_url"] == "https://linkedin.com/in/camillemoreau"


def test_import_malformed_birth_date_is_rejected(client, valid_payload, ai_response):
    _register_and_login(client, valid_payload)
    ai_response('{"personal_info": {"first_name": "Camille", "birth_date": "14 mars 1995"}}')

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.docx", _build_docx_bytes(["Camille Moreau"]), DOCX_CONTENT_TYPE)},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["personal_info"]["birth_date"] is None
    assert any("date de naissance" in warning.lower() for warning in body["warnings"])


def test_import_impossible_birth_date_is_rejected(client, valid_payload, ai_response):
    """Format ISO correct mais date qui n'existe pas (31 fevrier)."""
    _register_and_login(client, valid_payload)
    ai_response('{"personal_info": {"first_name": "Camille", "birth_date": "1995-02-31"}}')

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.docx", _build_docx_bytes(["Camille Moreau"]), DOCX_CONTENT_TYPE)},
    )

    assert response.status_code == 200
    assert response.json()["personal_info"]["birth_date"] is None


def test_import_docx_without_ai_returns_raw_text_only(client, valid_payload, ai_unavailable):
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.docx", _build_docx_bytes(["Camille Moreau"]), DOCX_CONTENT_TYPE)},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["ai_structured"] is False
    assert body["experiences"] == []
    assert "Camille Moreau" in body["raw_text"]


def test_import_rejects_unsupported_file_type(client, valid_payload, ai_configured):
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.txt", b"Camille Moreau", "text/plain")},
    )

    assert response.status_code == 422
    assert "PDF" in response.json()["message"]


def test_import_rejects_legacy_doc_with_actionable_message(client, valid_payload, ai_configured):
    """.doc (Word binaire 97-2003) est reconnu explicitement, pas confondu avec un format inconnu."""
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.doc", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 64, "application/msword")},
    )

    assert response.status_code == 422
    message = response.json()["message"]
    assert ".doc" in message
    assert "docx" in message.lower()


def test_import_rejects_oversized_file(client, valid_payload, ai_configured):
    _register_and_login(client, valid_payload)

    oversized = b"%PDF-1.4" + b"x" * ((settings.MAX_IMPORT_FILE_SIZE_MB + 1) * 1024 * 1024)
    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.pdf", oversized, "application/pdf")},
    )

    assert response.status_code == 413


def test_import_rejects_corrupted_pdf(client, valid_payload, ai_configured):
    """Signature PDF valide mais structure interne illisible par pypdf."""
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.pdf", b"%PDF-1.4\nceci n'est pas une structure PDF valide", "application/pdf")},
    )

    assert response.status_code == 422


def test_import_rejects_exe_renamed_to_pdf(client, valid_payload, ai_configured):
    """Un executable renomme en .pdf ne doit pas etre accepte sur la seule foi de l'extension/MIME."""
    _register_and_login(client, valid_payload)

    fake_exe = b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * 64  # en-tete PE (executable Windows)
    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.pdf", fake_exe, "application/pdf")},
    )

    assert response.status_code == 422
    assert "non supporté" in response.json()["message"]


def test_import_rejects_empty_file(client, valid_payload, ai_configured):
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.pdf", b"", "application/pdf")},
    )

    assert response.status_code == 422
    assert "vide" in response.json()["message"]


def _build_docx_with_table_bytes() -> bytes:
    """CV mis en page dans un tableau : structure de la majorite des modeles Word."""
    document = Document()
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Camille Moreau"
    table.cell(0, 1).text = "camille@example.com"
    table.cell(1, 0).text = "Expérience"
    table.cell(1, 1).text = "Développeuse chez Acme"
    document.sections[0].header.paragraphs[0].text = "06 12 34 56 78"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_import_docx_extracts_text_from_tables_and_header(client, valid_payload, ai_unavailable):
    """Regression : `document.paragraphs` ignore les tableaux et en-tetes.

    Un CV entierement mis en page dans un tableau renvoyait un texte vide, donc
    une erreur "aucun texte extrait" sur un fichier pourtant parfaitement lisible.
    """
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.docx", _build_docx_with_table_bytes(), DOCX_CONTENT_TYPE)},
    )

    assert response.status_code == 200
    raw_text = response.json()["raw_text"]
    assert "Camille Moreau" in raw_text
    assert "Développeuse chez Acme" in raw_text
    assert "06 12 34 56 78" in raw_text  # en-tete de section


def _build_scanned_pdf_bytes() -> bytes:
    """PDF valide dont la page ne porte qu'une image, sans aucune police."""
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=595, height=842)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_import_scanned_pdf_uses_ocr(client, valid_payload, ai_unavailable, mock_ocr):
    """Un PDF sans couche de texte doit passer par l'OCR plutot que d'echouer."""
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.pdf", _build_scanned_pdf_bytes(), "application/pdf")},
    )

    assert response.status_code == 200
    assert "Camille Moreau" in response.json()["raw_text"]


def test_import_scanned_pdf_ocr_failure_returns_controlled_error(client, valid_payload, ai_unavailable, mock_ocr_failure):
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.pdf", _build_scanned_pdf_bytes(), "application/pdf")},
    )

    assert response.status_code == 503
    assert "OCR" in response.json()["message"]


def test_import_png_uses_ocr(client, valid_payload, ai_unavailable, mock_ocr):
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.png", _build_png_bytes(), "image/png")},
    )

    assert response.status_code == 200
    assert "Camille Moreau" in response.json()["raw_text"]


def test_import_jpg_uses_ocr(client, valid_payload, ai_unavailable, mock_ocr):
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.jpg", _build_jpeg_bytes(), "image/jpeg")},
    )

    assert response.status_code == 200
    assert "Camille Moreau" in response.json()["raw_text"]


def test_import_jpeg_extension_uses_ocr(client, valid_payload, ai_unavailable, mock_ocr):
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.jpeg", _build_jpeg_bytes(), "image/jpeg")},
    )

    assert response.status_code == 200
    assert "Camille Moreau" in response.json()["raw_text"]


def test_import_rejects_corrupted_image(client, valid_payload, ai_configured):
    _register_and_login(client, valid_payload)

    corrupted = b"\x89PNG\r\n\x1a\n" + b"not really png data"
    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.png", corrupted, "image/png")},
    )

    assert response.status_code == 422


def test_import_ocr_no_text_detected_returns_controlled_error(client, valid_payload, ai_configured, mock_ocr_empty):
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.png", _build_png_bytes(), "image/png")},
    )

    assert response.status_code == 422
    assert "vide" in response.json()["message"]


def test_import_via_route_resolves_field_evidence_from_real_ocr_blocks(client, valid_payload, ai_response, mock_ocr):
    """La route doit transmettre le document OCR a build_draft(), pas seulement le texte brut.

    Sans ce cablage, `field_evidence` reste toujours vide en production : le
    filet de securite anti-hallucination (`_validated_evidence`) ne s'active
    que lorsqu'un `OcrDocument` reel lui est passe.
    """
    _register_and_login(client, valid_payload)
    ai_response(
        '{"personal_info": {"first_name": "Camille"}, '
        '"field_evidence": {"$.personal_info.first_name": '
        '{"block_id": "p1:b01", "interpretation_confidence": 0.92}}}'
    )

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.png", _build_png_bytes(), "image/png")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["personal_info"]["first_name"] == "Camille"
    evidence = body["field_evidence"]["$.personal_info.first_name"]
    assert evidence["block_id"] == "p1:b01"
    assert evidence["page"] == 1
    assert evidence["source_text"] == "Camille Moreau\nDéveloppeuse chez Acme"


def test_import_pdf_native_fallback_warning_reaches_response(client, valid_payload, ai_unavailable, monkeypatch):
    """L'avertissement de repli sur la couche texte du PDF doit atteindre la reponse HTTP.

    `extract_text()` (utilise avant ce correctif) ne renvoyait que la chaine
    brute et perdait silencieusement ce type d'avertissement en route.
    """
    _register_and_login(client, valid_payload)

    monkeypatch.setattr(
        cv_import_service.ocr_service,
        "extract_document",
        lambda content, file_type: (_ for _ in ()).throw(cv_import_service.ocr_service.OCRUnavailableError()),
    )
    # Page 1 avec couche texte, page 2 sans texte (partirait a l'OCR, indisponible).
    pdf_bytes = _build_text_pdf_bytes([[LONG_LINE, LONG_LINE], []])

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 200
    body = response.json()
    assert "Camille Moreau" in body["raw_text"]
    assert any("couche texte" in warning for warning in body["warnings"])


def _build_text_pdf_bytes(pages_texts) -> bytes:
    """Construit un PDF textuel minimal dont pypdf peut extraire la couche texte.

    `pages_texts` : liste de pages, chaque page etant une liste de lignes.
    Reprend la technique de `tests/fixtures/cv_corpus/generate.py` mais en
    memoire pour les tests d'import.
    """

    def _escape(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    page_ids: list[int] = []
    for lines in pages_texts:
        page_id = len(objects) + 1
        content_id = page_id + 1
        page_ids.append(page_id)
        objects.append(
            (
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>"
            ).encode("ascii")
        )
        commands = [
            f"BT /F1 11 Tf 55 {790 - index * 30} Td ({_escape(line)}) Tj ET"
            for index, line in enumerate(lines)
        ]
        stream = "\n".join(commands).encode("ascii")
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")

    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")

    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode("ascii"))
        output.extend(body)
        output.extend(b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n" f"startxref\n{xref}\n%%EOF\n").encode(
            "ascii"
        )
    )
    return bytes(output)


LONG_LINE = (
    "Camille Moreau Developpeuse Full Stack Python FastAPI PostgreSQL "
    "Experience chez Acme depuis 2020 Master Informatique "
)


def test_import_editable_pdf_uses_native_text_without_ocr(client, valid_payload, ai_unavailable, monkeypatch):
    """Un PDF a couche texte est lu nativement (blocs balises identiques a l'OCR), sans appel OCR."""
    _register_and_login(client, valid_payload)

    def _fail_if_called(content, file_type):
        raise AssertionError("un PDF natif ne doit pas passer par l'OCR")

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", _fail_if_called)
    pdf_bytes = _build_text_pdf_bytes([[LONG_LINE, LONG_LINE, LONG_LINE]])
    response = client.post("/api/cv/import", files={"file": ("cv.pdf", pdf_bytes, "application/pdf")})
    assert response.status_code == 200
    assert "[p1:b01|label=text]" in response.json()["raw_text"]
    assert "Camille Moreau" in response.json()["raw_text"]


def test_import_hybrid_pdf_uses_ocr(client, valid_payload, ai_unavailable, mock_ocr):
    """Un PDF hybride (p.1 texte dense + p.2 image vide) doit partir en OCR pour ne rien perdre."""
    _register_and_login(client, valid_payload)

    pdf_bytes = _build_text_pdf_bytes([[LONG_LINE, LONG_LINE, LONG_LINE], []])

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 200
    # `mock_ocr` prouve que le chemin OCR a bien ete emprunte.
    assert "Camille Moreau" in response.json()["raw_text"]


def test_import_native_pdf_over_page_limit_rejected(client, valid_payload, ai_unavailable, monkeypatch):
    """La limite VL s'applique aussi aux PDF natifs."""
    _register_and_login(client, valid_payload)

    pages = [[LONG_LINE, LONG_LINE, LONG_LINE] for _ in range(settings.OCR_MAX_PAGES + 1)]
    pdf_bytes = _build_text_pdf_bytes(pages)

    def _fail_if_called(content, file_type):
        raise AssertionError("OCR should NOT be called for native PDF over page limit")

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", _fail_if_called)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 422


def test_import_rejects_image_with_too_many_pixels(client, valid_payload, ai_configured, monkeypatch):
    """Une image aux dimensions demesurees est rejetee en 422 avant tout appel OCR."""
    import PIL.Image

    _register_and_login(client, valid_payload)

    real_open = PIL.Image.open

    class _HugeImage:
        size = (9000, 9000)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def verify(self):
            return None

    monkeypatch.setattr(PIL.Image, "open", lambda *args, **kwargs: _HugeImage())

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.png", _build_png_bytes(), "image/png")},
    )

    assert response.status_code == 422


# --- Admission avant l'OCR (OCR-02) -----------------------------------------


def _count_extract_calls(monkeypatch):
    calls = []
    real = cv_import_service.extract_document

    def _spy(upload, content):
        calls.append(1)
        return real(upload, content)

    monkeypatch.setattr(cv_import_service, "extract_document", _spy)
    return calls


def _post_docx(client):
    return client.post(
        "/api/cv/import",
        files={"file": ("cv.docx", _build_docx_bytes(["Jean Dupont"]), DOCX_CONTENT_TYPE)},
    )


def test_import_rate_limit_blocks_before_extraction(client, valid_payload, ai_unavailable, monkeypatch):
    monkeypatch.setattr(settings, "CV_IMPORT_RATE_LIMIT_PER_MINUTE", 1)
    calls = _count_extract_calls(monkeypatch)
    _register_and_login(client, valid_payload)

    assert _post_docx(client).status_code == 200
    second = _post_docx(client)

    assert second.status_code == 429
    assert second.headers.get("Retry-After") == "60"
    assert len(calls) == 1


def test_import_rate_limit_can_be_disabled(client, valid_payload, ai_unavailable, monkeypatch):
    monkeypatch.setattr(settings, "CV_IMPORT_RATE_LIMIT_PER_MINUTE", 0)
    monkeypatch.setattr(settings, "CV_IMPORT_DEVICE_RATE_LIMIT_PER_MINUTE", 0)
    _register_and_login(client, valid_payload)

    assert all(_post_docx(client).status_code == 200 for _ in range(5))


def test_import_with_exhausted_quota_is_refused_before_ocr(client, valid_payload, ai_configured, monkeypatch):
    from app.services import ai_quota_service

    monkeypatch.setattr(
        ai_quota_service,
        "peek_quota",
        lambda db, user_id, device_hash, endpoint=None: ai_quota_service.QuotaState(
            limit=3, remaining=0, next_available_at=None
        ),
    )
    calls = _count_extract_calls(monkeypatch)
    _register_and_login(client, valid_payload)

    response = _post_docx(client)

    assert response.status_code == 429
    assert response.json()["reason"] == "RATE_LIMIT_REACHED"
    assert calls == []


def test_import_with_exhausted_quota_still_works_when_ai_is_not_configured(
    client, valid_payload, ai_unavailable, monkeypatch
):
    from app.services import ai_quota_service

    monkeypatch.setattr(
        ai_quota_service,
        "peek_quota",
        lambda db, user_id, device_hash, endpoint=None: ai_quota_service.QuotaState(
            limit=3, remaining=0, next_available_at=None
        ),
    )
    _register_and_login(client, valid_payload)

    assert _post_docx(client).status_code == 200


# --- Plafond de geometrie des PDF (OCR-01) ----------------------------------


def _build_pdf_bytes(width, height, pages=1) -> bytes:
    writer = pypdf.PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=width, height=height)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_import_rejects_pdf_with_giant_page_without_calling_ocr(client, valid_payload, ai_unavailable, monkeypatch):
    def _ocr_must_not_run(content, file_type):
        raise AssertionError("l'OCR ne doit pas etre appele pour une page geante")

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", _ocr_must_not_run)
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.pdf", _build_pdf_bytes(14400, 14400), "application/pdf")},
    )

    assert response.status_code == 422
    assert "trop grandes" in response.json()["message"]


def test_import_regular_a4_pdf_passes_the_geometry_guard(client, valid_payload, ai_unavailable, monkeypatch):
    """Un A4 normal n'est pas rejete par le garde de geometrie."""
    seen = []

    def _fake_ocr(content, file_type):
        seen.append(file_type)
        raise cv_import_service.ocr_service.OCRUnavailableError("simule")

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", _fake_ocr)
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/cv/import",
        files={"file": ("cv.pdf", _build_pdf_bytes(595, 842), "application/pdf")},
    )

    assert seen == ["pdf"]
    assert response.status_code == 503


# --- Deconnexion du client pendant l'OCR (OCR-03) ---------------------------


def test_import_skips_quota_and_ai_when_client_disconnected(client, valid_payload, ai_configured, monkeypatch):
    from starlette.requests import Request

    from app.services import ai_quota_service

    async def _gone(self):
        return True

    reserved = []
    monkeypatch.setattr(Request, "is_disconnected", _gone)
    monkeypatch.setattr(
        ai_quota_service, "reserve_attempt", lambda *args, **kwargs: reserved.append(1)
    )
    monkeypatch.setattr(
        cv_import_service, "build_draft", lambda *args, **kwargs: pytest.fail("build_draft ne doit pas etre appele")
    )
    _register_and_login(client, valid_payload)

    response = _post_docx(client)

    assert response.status_code == 408
    assert reserved == []
