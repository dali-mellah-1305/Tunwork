"""Extraction de la photo d'identite d'un CV importe (services/cv_photo_extraction.py).

Le portrait de test est un dessin (aucune personne reelle), reconnu par le vrai
detecteur de visage OpenCV : ces tests exercent la detection, sans la simuler.
"""

import base64
import io
import json
from pathlib import Path
from types import SimpleNamespace

import fitz
import pytest
from docx import Document
from fastapi import UploadFile
from PIL import Image, ImageDraw, ImageFilter

from app.core.config import settings
from app.services import cv_import_jobs, cv_import_service, cv_photo_extraction, legacy_doc, ocr_service, vision_ocr
from app.services.ai import service as ai_service

FIXTURES = Path(__file__).parent / "fixtures" / "cv_formats"
PHOTO_BOX = [571, 100, 724, 269]  # position de la photo sur la page de test


def _portrait(size=(400, 520)) -> Image.Image:
    scale = size[0] / 400
    skin, hair = (224, 186, 160), (52, 38, 30)
    image = Image.new("RGB", size, (205, 215, 225))
    draw = ImageDraw.Draw(image)

    def box(x0, y0, x1, y1):
        return tuple(int(value * scale) for value in (x0, y0, x1, y1))

    draw.ellipse(box(60, 400, 340, 760), fill=(40, 50, 75))
    draw.rectangle(box(165, 320, 235, 430), fill=(201, 167, 144))
    draw.ellipse(box(95, 70, 305, 300), fill=hair)
    draw.ellipse(box(110, 100, 290, 350), fill=skin)
    for x in (150, 250):
        draw.rectangle(box(x - 28, 172, x + 28, 182), fill=hair)
        draw.ellipse(box(x - 24, 192, x + 24, 216), fill=(250, 250, 250))
        draw.ellipse(box(x - 12, 192, x + 12, 216), fill=(30, 25, 25))
    draw.polygon([(int(200 * scale), int(205 * scale)), (int(183 * scale), int(268 * scale)),
                  (int(217 * scale), int(268 * scale))], fill=(184, 153, 131))
    draw.ellipse(box(158, 292, 242, 318), fill=(150, 70, 70))
    return image.filter(ImageFilter.GaussianBlur(2 * scale))


def _logo(size=(300, 300)) -> Image.Image:
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    draw.ellipse((30, 30, 270, 270), fill=(20, 80, 160))
    draw.rectangle((130, 50, 170, 250), fill=(240, 180, 30))
    return image


def _jpeg(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=90)
    return buffer.getvalue()


def _png(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def _pdf_with(*images, text="Camille Moreau, developpeuse Python chez Acme depuis 2020, Tunis, Tunisie") -> bytes:
    """Page A4 avec couche texte et images incorporees (rectangle en points -> image)."""
    document = fitz.open()
    page = document.new_page(width=595, height=842)
    page.insert_text((230, 80), text, fontsize=9)
    for rect, image in images:
        page.insert_image(fitz.Rect(*rect), stream=_jpeg(image))
    data = document.tobytes()
    document.close()
    return data


def _scan_page(with_photo=True) -> Image.Image:
    """Page scannee A4 a 200 DPI, photo collee a la position PHOTO_BOX."""
    page = Image.new("RGB", (1653, 2339), "white")
    if with_photo:
        page.paste(_portrait((280, 358)), (165, 1336))
    return page


def _ocr_page(number=1, box=None, checked=False):
    return ocr_service.OcrPage(page_number=number, blocks=(), photo_box=box, photo_checked=checked)


def _ocr_document(*pages):
    return ocr_service.OcrDocument(engine="test", version="1", raw_text="x", pages=tuple(pages))


def _open(photo: bytes) -> Image.Image:
    return Image.open(io.BytesIO(photo))


# --- PDF natif : image incorporee, filtree par la detection de visage -----------


def test_native_pdf_keeps_the_portrait_and_ignores_the_logo():
    content = _pdf_with(((40, 60, 80, 100), _logo()), ((40, 120, 160, 276), _portrait()))

    photo = cv_photo_extraction.extract("pdf", content, None)

    assert photo is not None
    image = _open(photo)
    assert image.format == "JPEG"
    assert image.width < image.height  # le portrait, pas le logo carre
    assert cv_photo_extraction._largest_face(image) is not None


@pytest.mark.parametrize(
    "images",
    [
        (),
        (((40, 60, 200, 220), _logo()),),
        (((40, 60, 60, 80), _portrait((60, 78))),),  # 20 pt : icone, trop petite pour etre une photo
    ],
    ids=["sans_image", "logo_seul", "icone"],
)
def test_native_pdf_without_a_portrait_has_no_photo(images):
    assert cv_photo_extraction.extract("pdf", _pdf_with(*images), None) is None


def test_existing_cv_fixtures_without_photo_yield_no_photo():
    for name in ("cv_natif_2col.pdf", "cv_scanne.pdf", "cv_mixte.pdf"):
        assert cv_photo_extraction.extract("pdf", (FIXTURES / name).read_bytes(), None) is None, name
    for name in ("cv_photo.jpg", "cv_scan.jpeg", "cv_capture.png", "cv_dense.png"):
        assert cv_photo_extraction.extract("image", (FIXTURES / name).read_bytes(), None) is None, name
    assert cv_photo_extraction.extract("docx", (FIXTURES / "cv_word.docx").read_bytes(), None) is None
    assert cv_photo_extraction.extract("doc", (FIXTURES / "cv_word.doc").read_bytes(), None) is None


# --- Pages lues par la vision : boite renvoyee par le modele ---------------------


def _scanned_pdf(page_image: Image.Image) -> bytes:
    document = fitz.open()
    page = document.new_page(width=595, height=842)
    page.insert_image(page.rect, stream=_jpeg(page_image))
    data = document.tobytes()
    document.close()
    return data


def test_image_page_is_cropped_on_the_vision_box():
    content = _png(_scan_page())

    photo = cv_photo_extraction.extract("image", content, _ocr_document(_ocr_page(box=tuple(PHOTO_BOX), checked=True)))

    image = _open(photo)
    assert abs(image.width - 279) <= 2 and abs(image.height - 357) <= 2
    assert cv_photo_extraction._largest_face(image) is not None


def test_scanned_pdf_page_is_cropped_on_the_vision_box():
    content = _scanned_pdf(_scan_page())

    photo = cv_photo_extraction.extract("pdf", content, _ocr_document(_ocr_page(box=tuple(PHOTO_BOX), checked=True)))

    image = _open(photo)
    assert image.height > image.width
    assert cv_photo_extraction._largest_face(image) is not None


def test_vision_saying_no_photo_is_trusted_without_a_local_search():
    content = _png(_scan_page())

    assert cv_photo_extraction.extract("image", content, _ocr_document(_ocr_page(checked=True))) is None
    assert cv_photo_extraction.extract(
        "pdf", _scanned_pdf(_scan_page()), _ocr_document(_ocr_page(checked=True))
    ) is None


def test_mixed_pdf_uses_the_box_of_its_original_page_number():
    document = fitz.open()
    first = document.new_page(width=595, height=842)
    first.insert_text((55, 80), "Camille Moreau, developpeuse Python chez Acme depuis 2020", fontsize=10)
    second = document.new_page(width=595, height=842)
    second.insert_image(second.rect, stream=_jpeg(_scan_page()))
    content = document.tobytes()
    document.close()

    photo = cv_photo_extraction.extract(
        "pdf", content, _ocr_document(_ocr_page(1), _ocr_page(2, box=tuple(PHOTO_BOX), checked=True))
    )

    assert cv_photo_extraction._largest_face(_open(photo)) is not None


# --- Moteur local : page image non regardee par la vision ------------------------


def test_local_engine_page_is_cropped_around_the_detected_face():
    content = _png(_scan_page())

    photo = cv_photo_extraction.extract("image", content, _ocr_document(_ocr_page()))

    image = _open(photo)
    assert image.width < 800 and image.height < 800  # cadrage, pas la page entiere
    assert cv_photo_extraction._largest_face(image) is not None


def test_portrait_alone_as_an_image_is_kept_whole():
    photo = cv_photo_extraction.extract("image", _jpeg(_portrait()), None)

    assert _open(photo).size == (394, 512)  # 400x520 ramene a 512 px de haut, sans recadrage


# --- DOCX et DOC --------------------------------------------------------------------


def _docx_bytes(document) -> bytes:
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_docx_photo_in_the_body_is_found_among_logos():
    document = Document()
    document.add_paragraph("Camille Moreau")
    document.add_picture(io.BytesIO(_png(_logo())))
    document.add_picture(io.BytesIO(_png(_portrait())))

    assert cv_photo_extraction._largest_face(
        _open(cv_photo_extraction.extract("docx", _docx_bytes(document), None))
    ) is not None


def test_docx_photo_in_the_header_is_found():
    document = Document()
    document.add_paragraph("Camille Moreau")
    header = document.sections[0].header
    header.is_linked_to_previous = False
    header.paragraphs[0].add_run().add_picture(io.BytesIO(_png(_portrait())))

    assert cv_photo_extraction.extract("docx", _docx_bytes(document), None) is not None


def test_docx_with_only_a_logo_has_no_photo():
    document = Document()
    document.add_picture(io.BytesIO(_png(_logo())))

    assert cv_photo_extraction.extract("docx", _docx_bytes(document), None) is None


def test_real_word_doc_photo_is_found_alongside_its_text():
    """Fichier reellement ecrit par Microsoft Word (voir fixtures/cv_formats/generate.py)."""
    content = (FIXTURES / "cv_word_photo.doc").read_bytes()

    photo = cv_photo_extraction.extract("doc", content, None)

    assert cv_photo_extraction._largest_face(_open(photo)) is not None
    assert "Camille Exemple" in legacy_doc.extract_text(content)


def test_doc_images_are_found_by_signature_inside_ole_streams(monkeypatch):
    portrait, logo = _jpeg(_portrait()), _png(_logo())
    streams = {"Data": b"\x00" * 40 + logo + b"\x00" * 10 + portrait + b"\x00" * 10}

    class _FakeOle:
        def __init__(self, stream):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def exists(self, name):
            return name in streams

        def openstream(self, name):
            return io.BytesIO(streams[name])

    monkeypatch.setattr(legacy_doc.olefile, "OleFileIO", _FakeOle)

    images = legacy_doc.extract_images(b"ole")

    assert len(images) >= 2
    assert cv_photo_extraction._largest_face(_open(cv_photo_extraction.extract("doc", b"ole", None))) is not None


def test_doc_without_a_readable_container_has_no_photo():
    assert legacy_doc.extract_images(b"pas un fichier ole") == []
    assert cv_photo_extraction.extract("doc", b"pas un fichier ole", None) is None


# --- Garanties ----------------------------------------------------------------------


def test_exif_metadata_never_survives_in_the_photo():
    exif = Image.Exif()
    exif[0x010F] = "Telephone-Exemple"
    buffer = io.BytesIO()
    _portrait().save(buffer, "JPEG", exif=exif)

    photo = cv_photo_extraction.extract("image", buffer.getvalue(), None)

    assert not dict(_open(photo).getexif())


def test_photo_size_is_bounded():
    photo = cv_photo_extraction.extract("image", _jpeg(_portrait((1200, 1560))), None)

    assert max(_open(photo).size) == 512
    assert len(photo) < 200_000


def test_extraction_failure_never_breaks_the_import(monkeypatch):
    def _boom(*args):
        raise RuntimeError("detecteur indisponible")

    monkeypatch.setattr(cv_photo_extraction, "_largest_face", _boom)

    assert cv_photo_extraction.extract("image", _jpeg(_portrait()), None) is None
    extracted = cv_import_service.extract_document(
        UploadFile(file=io.BytesIO(b""), filename="cv.pdf"), (FIXTURES / "cv_natif_2col.pdf").read_bytes()
    )
    assert "Société Exemple Tech" in extracted.raw_text


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "571,100,724,269",
        [571, 100, 724],
        [724, 100, 571, 269],  # bornes inversees
        [571, 100, 724, 1200],  # hors de la page
        [0, 0, 1000, 1000],  # toute la page : ce n'est pas une photo d'identite
        [500, 500, 503, 503],  # minuscule
        [500, 100, 520, 700],  # bandeau
        [True, 100, 724, 269],
    ],
)
def test_implausible_vision_boxes_are_rejected(raw):
    assert vision_ocr._valid_photo_box(raw, 1653, 2339) is None


def test_plausible_vision_box_is_accepted():
    assert vision_ocr._valid_photo_box(PHOTO_BOX, 1653, 2339) == tuple(PHOTO_BOX)


# --- Parcours complet : la photo arrive dans le brouillon ------------------------


class _FakeGemini:
    def __init__(self, answer):
        self.calls = []
        client = self

        class _Completions:
            def create(self, **kwargs):
                client.calls.append(kwargs)
                message = SimpleNamespace(content=answer(kwargs))
                return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="stop")], usage=None)

        self.chat = SimpleNamespace(completions=_Completions())


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def test_vision_box_reaches_the_draft_in_the_same_ocr_call(client, valid_payload, monkeypatch):
    def _answer(kwargs):
        if kwargs["response_format"]["json_schema"]["name"] == "cv_ocr":
            return json.dumps({"blocks": [{"label": "text", "text": "Camille Moreau"}], "photo_box": PHOTO_BOX})
        return json.dumps({"personal_info": {"first_name": "Camille"}})

    fake = _FakeGemini(_answer)
    monkeypatch.setattr(settings, "OCR_VISION_ENABLED", True)
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODELS", "")
    monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: (fake,))
    monkeypatch.setattr(cv_import_jobs, "submit", lambda function, *args: function(*args))
    _register_and_login(client, valid_payload)

    job_id = client.post(
        "/api/cv/import/jobs", files={"file": ("cv.png", _png(_scan_page()), "image/png")}
    ).json()["job_id"]
    body = client.get(f"/api/cv/import/jobs/{job_id}").json()

    assert body["status"] == "done", body.get("error")
    data_url = body["result"]["photo_data_url"]
    assert data_url.startswith("data:image/jpeg;base64,")
    image = _open(base64.b64decode(data_url.split(",", 1)[1]))
    assert cv_photo_extraction._largest_face(image) is not None
    assert len(fake.calls) == 2  # OCR + structuration : aucun appel de plus pour la photo
    assert "photo_ms" in body["timings"]


def test_photo_is_in_the_synchronous_route_too_and_absent_without_photo(client, valid_payload, monkeypatch):
    monkeypatch.setattr(settings, "CV_IMPORT_RATE_LIMIT_PER_MINUTE", 0)
    monkeypatch.setattr(settings, "CV_IMPORT_DEVICE_RATE_LIMIT_PER_MINUTE", 0)
    _register_and_login(client, valid_payload)

    with_photo = client.post(
        "/api/cv/import",
        files={"file": ("cv.pdf", _pdf_with(((40, 120, 160, 276), _portrait())), "application/pdf")},
    ).json()
    without_photo = client.post(
        "/api/cv/import", files={"file": ("cv.pdf", _pdf_with(), "application/pdf")}
    ).json()

    assert with_photo["photo_data_url"].startswith("data:image/jpeg;base64,")
    assert without_photo["photo_data_url"] is None


def test_kept_photo_is_accepted_by_the_existing_photo_endpoint(client, valid_payload):
    """Le JPEG produit passe la validation de POST /cv/{id}/photo, utilisee par le frontend."""
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]
    photo = cv_photo_extraction.extract("image", _jpeg(_portrait()), None)

    response = client.post(f"/api/cv/{cv_id}/photo", files={"file": ("photo.jpg", photo, "image/jpeg")})

    assert response.status_code == 200, response.text
    assert response.json()["photo_url"].startswith("/api/uploads/cv_photos/")
