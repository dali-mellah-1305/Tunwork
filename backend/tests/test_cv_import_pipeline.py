"""Pipeline d'import complet : un test par format, jobs en tache de fond, budget, LLM.

Les fichiers de tests/fixtures/cv_formats (CV fictif de 2 pages en deux
colonnes, voir generate.py) passent par la vraie route
POST /api/cv/import/jobs : routage, extraction native (PDF, DOC, DOCX), OCR
(simule ici, reel dans test_pipeline_real_runtime_under_two_minutes),
validation Pydantic et ecriture du resultat dans MongoDB (mongomock).
"""

import json
import os
import time
import unicodedata
from pathlib import Path

import fitz
import pytest

from app.core.config import settings
from app.services import cv_import_jobs, cv_import_service, ocr_service, pipeline_timing
from app.services.ai import service as ai_service

FIXTURES = Path(__file__).parent / "fixtures" / "cv_formats"
MANIFEST = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": cv_import_service.DOCX_CONTENT_TYPE,
    ".doc": "application/msword",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}
OCR_TEXT = "Texte reconnu par OCR"


def _fold(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(char for char in normalized if not unicodedata.combining(char)).casefold()


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def _upload(client, name):
    path = FIXTURES / name
    return client.post(
        "/api/cv/import/jobs", files={"file": (name, path.read_bytes(), CONTENT_TYPES[path.suffix])}
    )


@pytest.fixture
def inline_jobs(monkeypatch):
    """Execute le job dans le thread du test (deterministe) au lieu du pool."""
    monkeypatch.setattr(cv_import_jobs, "submit", lambda function, *args: function(*args))


@pytest.fixture
def ocr_calls(monkeypatch):
    """OCR simule : enregistre le nombre de pages recues, renvoie un bloc par page."""
    calls = []

    def _fake(content, file_type):
        pages = 1
        if file_type == "pdf":
            with fitz.open(stream=content, filetype="pdf") as document:
                pages = document.page_count
        calls.append((file_type, pages))
        ocr_pages = tuple(
            ocr_service.OcrPage(
                page_number=number,
                blocks=(ocr_service.OcrBlock(block_id=f"p{number}:b01", order=1, label="text", text=OCR_TEXT),),
            )
            for number in range(1, pages + 1)
        )
        return ocr_service.OcrDocument(
            engine="test", version="1", raw_text=ocr_service.document_markdown(ocr_pages), pages=ocr_pages
        )

    monkeypatch.setattr(cv_import_service.ocr_service, "extract_document", _fake)
    return calls


@pytest.fixture
def no_ai(monkeypatch):
    monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: ())


# --- Un test par format -------------------------------------------------------

# (fichier, pages envoyees a l'OCR, texte natif attendu)
FORMATS = [
    ("cv_natif_2col.pdf", [], True),
    ("cv_mixte.pdf", [("pdf", 1)], True),
    ("cv_scanne.pdf", [("pdf", 2)], False),
    ("cv_word.docx", [], True),
    ("cv_word.doc", [], True),
    ("cv_photo.jpg", [("image", 1)], False),
    ("cv_scan.jpeg", [("image", 1)], False),
    ("cv_capture.png", [("image", 1)], False),
    ("cv_dense.png", [("image", 1)], False),
]


@pytest.mark.parametrize(("name", "expected_ocr", "native"), FORMATS, ids=[item[0] for item in FORMATS])
def test_each_format_produces_text_and_a_stored_job(
    client, valid_payload, inline_jobs, ocr_calls, no_ai, db_session, name, expected_ocr, native
):
    _register_and_login(client, valid_payload)

    created = _upload(client, name)

    assert created.status_code == 202, created.text
    job_id = created.json()["job_id"]
    body = client.get(f"/api/cv/import/jobs/{job_id}").json()
    assert body["status"] == "done", body.get("error")
    raw_text = body["result"]["raw_text"]
    assert raw_text.strip()
    assert ocr_calls == expected_ocr
    if native:
        folded = _fold(raw_text)
        for anchor in MANIFEST["anchors_page1"]:
            assert _fold(anchor) in folded, anchor
    else:
        assert OCR_TEXT in raw_text
    # Resultat JSON persiste dans MongoDB, avec les durees par etape.
    stored = db_session[cv_import_jobs.COLLECTION].find_one({"_id": job_id})
    assert stored["result"]["raw_text"] == raw_text
    assert set(body["timings"]) >= {"router_ms", "ocr_ms", "llm_ms", "mongo_ms", "total_ms"}


def test_two_column_native_pdf_keeps_sidebar_and_body_apart(client, valid_payload, inline_jobs, ocr_calls, no_ai):
    _register_and_login(client, valid_payload)

    raw_text = client.get(
        "/api/cv/import/jobs/{0}".format(_upload(client, "cv_natif_2col.pdf").json()["job_id"])
    ).json()["result"]["raw_text"]

    # Toute la colonne laterale (CONTACT ... LANGUES) avant le corps (EXPERIENCE).
    assert raw_text.index("CONTACT") < raw_text.index("LANGUES") < raw_text.index("EXPÉRIENCE PROFESSIONNELLE")
    assert raw_text.index("PROFIL") < raw_text.index("Société Exemple Tech")


# --- Jobs -----------------------------------------------------------------------


def test_job_creation_returns_immediately_with_a_job_id(client, valid_payload, monkeypatch, no_ai):
    submitted = []
    monkeypatch.setattr(cv_import_jobs, "submit", lambda function, *args: submitted.append(args))
    _register_and_login(client, valid_payload)

    response = _upload(client, "cv_word.docx")

    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    assert len(submitted) == 1  # le traitement est delegue au pool, pas fait dans la requete
    assert client.get("/api/cv/import/jobs/{0}".format(response.json()["job_id"])).json()["status"] == "queued"


def test_invalid_file_is_refused_before_creating_a_job(client, valid_payload, inline_jobs, db_session):
    _register_and_login(client, valid_payload)

    response = client.post("/api/cv/import/jobs", files={"file": ("cv.pdf", b"MZ\x90\x00", "application/pdf")})

    assert response.status_code == 422
    assert db_session[cv_import_jobs.COLLECTION].count_documents({}) == 0


def test_job_error_keeps_the_business_status_and_message(client, valid_payload, inline_jobs, monkeypatch, no_ai):
    _register_and_login(client, valid_payload)
    monkeypatch.setattr(
        cv_import_service.ocr_service,
        "extract_document",
        lambda content, file_type: (_ for _ in ()).throw(ocr_service.OCRUnavailableError()),
    )

    job_id = _upload(client, "cv_scanne.pdf").json()["job_id"]
    body = client.get(f"/api/cv/import/jobs/{job_id}").json()

    assert body["status"] == "error"
    assert body["error"]["status_code"] == 503
    assert "OCR" in body["error"]["message"]


def test_job_of_another_user_is_not_visible(client, valid_payload, inline_jobs, ocr_calls, no_ai):
    _register_and_login(client, valid_payload)
    job_id = _upload(client, "cv_word.docx").json()["job_id"]
    client.post("/api/auth/logout")
    _register_and_login(client, {**valid_payload, "email": "autre@example.com"})

    assert client.get(f"/api/cv/import/jobs/{job_id}").status_code == 404


def test_job_past_its_deadline_is_reported_as_timeout(client, valid_payload, monkeypatch, db_session, no_ai):
    monkeypatch.setattr(cv_import_jobs, "submit", lambda function, *args: None)  # worker bloque
    _register_and_login(client, valid_payload)
    job_id = _upload(client, "cv_word.docx").json()["job_id"]
    db_session[cv_import_jobs.COLLECTION].update_one(
        {"_id": job_id}, {"$set": {"status": "running", "deadline_at": cv_import_jobs._now().replace(year=2000)}}
    )

    body = client.get(f"/api/cv/import/jobs/{job_id}").json()

    assert body["status"] == "error"
    assert body["error"]["status_code"] == 504
    assert body["error"]["reason"] == "timeout"
    # Un resultat tardif du worker n'ecrase pas le statut de timeout.
    assert cv_import_jobs.complete(db_session, job_id, {"raw_text": "tardif"}) is False


def test_job_without_enough_budget_left_for_the_llm_times_out(
    client, valid_payload, inline_jobs, ocr_calls, no_ai, monkeypatch
):
    monkeypatch.setattr(settings, "CV_IMPORT_TIMEOUT_SECONDS", 5.0)  # < budget minimal du LLM
    _register_and_login(client, valid_payload)

    body = client.get("/api/cv/import/jobs/{0}".format(_upload(client, "cv_word.docx").json()["job_id"])).json()

    assert body["status"] == "error"
    assert body["error"]["reason"] == "timeout"


# --- Budget global ---------------------------------------------------------------


def test_ocr_read_timeout_is_capped_by_the_remaining_pipeline_budget(monkeypatch):
    import httpx

    seen = {}

    def handler(request):
        seen["read"] = request.extensions["timeout"]["read"]
        return httpx.Response(200, json={"errorCode": 0, "pages": [], "timings": {"render_ms": 5, "ocr_ms": 10}})

    ocr_service.close_client()
    monkeypatch.setattr(ocr_service, "_client", httpx.Client(transport=httpx.MockTransport(handler)))
    with pipeline_timing.track(20.0) as timings:
        ocr_service.extract_document(b"%PDF-1.4", "pdf")

    assert seen["read"] <= 20.0
    assert timings.stages["pdf_render"] == 5
    ocr_service.close_client()


def test_ocr_is_not_started_when_the_budget_is_exhausted(monkeypatch):
    with pipeline_timing.track(1.0):
        with pytest.raises(ocr_service.OCRTimeoutError):
            ocr_service.extract_document(b"image", "image")


# --- LLM : schema impose, une relance au plus --------------------------------


def test_parse_cv_request_imposes_the_json_schema_and_reasoning_effort(monkeypatch):
    seen = {}

    def _fake(system_prompt, user_content, **kwargs):
        seen.update(kwargs)
        return "{}", settings.GEMINI_MODEL

    monkeypatch.setattr(ai_service, "_complete_with_model", _fake)
    monkeypatch.setattr(settings, "GEMINI_PARSE_REASONING_EFFORT", "low")

    ai_service.parse_cv_text("CV")

    assert seen["response_format"]["type"] == "json_schema"
    schema = seen["response_format"]["json_schema"]["schema"]
    assert "start_date" in schema["properties"]["experiences"]["items"]["properties"]
    assert seen["reasoning_effort"] == "low"


def test_invalid_llm_output_is_retried_once_with_the_validation_errors(monkeypatch):
    monkeypatch.setattr(ai_service, "is_configured", lambda: True)
    calls = []

    def _parse(raw_text, correction=None):
        calls.append(correction)
        if len(calls) == 1:
            return {"experiences": [{"job_title": "x" * 151, "company": "Acme"}]}
        return {"experiences": [{"job_title": "Développeuse", "company": "Acme"}]}

    monkeypatch.setattr(ai_service, "parse_cv_text", _parse)

    draft = cv_import_service.build_draft("CV")

    assert draft.ai_structured is True
    assert draft.experiences[0].job_title == "Développeuse"
    assert len(calls) == 2
    assert calls[0] is None and "job_title" in calls[1]


def test_non_json_llm_output_is_retried_once_then_degrades(monkeypatch):
    monkeypatch.setattr(ai_service, "is_configured", lambda: True)
    calls = []

    def _parse(raw_text, correction=None):
        calls.append(correction)
        raise ai_service.AIInvalidJSONError()

    monkeypatch.setattr(ai_service, "parse_cv_text", _parse)

    draft = cv_import_service.build_draft("CV")

    assert draft.ai_structured is False
    assert len(calls) == 2  # un appel + une seule relance


# --- Integration reelle (opt-in) ---------------------------------------------------


@pytest.mark.paddleocr_integration
@pytest.mark.skipif(
    os.getenv("RUN_PIPELINE_INTEGRATION") != "1",
    reason="Definir RUN_PIPELINE_INTEGRATION=1 avec le runtime OCR demarre et l'IA configuree.",
)
@pytest.mark.parametrize("name", [item[0] for item in FORMATS])
def test_pipeline_real_runtime_under_two_minutes(client, valid_payload, inline_jobs, monkeypatch, name):
    """Configuration de production (vision Gemini + LLM reels, runtime local en repli) : < 120 s par format."""
    from app.services.ai import client as ai_client

    monkeypatch.setattr(ai_service, "get_gemini_clients", ai_client.get_gemini_clients)
    monkeypatch.setattr(settings, "OCR_VISION_ENABLED", True)
    monkeypatch.setattr(settings, "CV_IMPORT_RATE_LIMIT_PER_MINUTE", 0)
    monkeypatch.setattr(settings, "CV_IMPORT_DEVICE_RATE_LIMIT_PER_MINUTE", 0)
    monkeypatch.setattr(settings, "AI_GENERATION_QUOTA_MAX", 1000)
    _register_and_login(client, valid_payload)

    started = time.monotonic()
    job_id = _upload(client, name).json()["job_id"]
    body = client.get(f"/api/cv/import/jobs/{job_id}").json()
    elapsed = time.monotonic() - started

    result = body.get("result") or {}
    print(
        f"\n{name}: {elapsed:.1f} s timings={body.get('timings')} ai_structured={result.get('ai_structured')} "
        f"experiences={len(result.get('experiences') or [])} skills={len(result.get('skills') or [])}"
    )
    assert body["status"] == "done", body.get("error")
    assert body["result"]["raw_text"].strip()
    folded = _fold(body["result"]["raw_text"])
    assert sum(_fold(anchor) in folded for anchor in MANIFEST["anchors_page1"]) >= 3
    assert elapsed < 120
