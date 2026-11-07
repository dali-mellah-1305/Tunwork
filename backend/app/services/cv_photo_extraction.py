"""Extraction de la photo d'identite d'un CV importe, tous formats confondus.

Mesure sur de vraies pages de CV : la boite renvoyee par l'OCR par vision tombe
au pixel pres sur les bords de la photo, y compris sur une page inclinee ; la
detection de visage locale (cascade de Haar OpenCV) trouve bien le visage mais
pas les bords de la photo. D'ou trois sources, par ordre de preference :

1. page lue par la vision Gemini : boite `photo_box` obtenue dans le meme appel
   que l'OCR, sans aucun envoi supplementaire ;
2. image incorporee (PDF natif, DOCX, DOC) : retenue seulement si un visage y est
   detecte localement, ce qui ecarte logos, icones et QR codes. Rien ne part
   chez le fournisseur d'IA pour ces formats ;
3. page image lue par le moteur local : recadrage autour du visage detecte.

Il s'agit uniquement de localiser une photo dans le document du candidat, jamais
d'identifier une personne. Ne leve jamais : une photo introuvable ou illisible ne
doit pas faire echouer l'import. Le resultat est un JPEG sans metadonnees, qui
n'est enregistre dans un CV qu'une fois le brouillon valide par le candidat.
"""

from __future__ import annotations

import io
import logging
import os
import threading
from functools import lru_cache
from typing import Any, Iterable, List, Optional, Sequence, Tuple

import fitz  # PyMuPDF
from docx import Document
from PIL import Image, ImageOps

from app.core.config import settings
from app.services import legacy_doc, ocr_service
from app.services.vision_ocr import flatten_to_rgb

logger = logging.getLogger("tunwork.cv_import")

_MAX_SIDE_PX = 512
_JPEG_QUALITY = 88
# En dessous, une image est un logo ou une icone : inexploitable comme photo.
_MIN_SIDE_PX = 48
_MIN_PDF_IMAGE_PT = 28.0  # ~1 cm
_RENDER_DPI = 300
_RENDER_MAX_SIDE_PX = 2400
# La photo d'un CV est en premiere page, au pire en deuxieme.
_MAX_PDF_PAGES = 2
# Au-dela, une image de PDF est une page scannee, pas une photo : on y cherche le visage.
_SCAN_IMAGE_COVERAGE = 0.5
_DETECTION_MAX_SIDE_PX = 1600
_MIN_FACE_PX = 32
_MIN_FACE_RATIO = 0.03
# Reglages valides par mesure : plus permissif, le texte dense produit de faux visages.
_FACE_SCALE_FACTOR = 1.1
_FACE_MIN_NEIGHBORS = 6
# Visage assez grand dans l'image : l'image est deja un portrait, gardee entiere.
_PORTRAIT_FACE_WIDTH_RATIO = 0.12
_READABLE_FORMATS = ("JPEG", "PNG", "GIF", "BMP", "TIFF", "WEBP")

_Face = Tuple[int, int, int, int]  # x, y, largeur, hauteur

_detector_lock = threading.Lock()


@lru_cache
def _face_detector() -> Any:
    import cv2

    return cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml"))


def warm_up() -> None:
    """Charge OpenCV et le detecteur au demarrage (~5 s a froid) plutot que dans le premier import."""
    try:
        _face_detector()
    except Exception as exc:  # OpenCV absent : les photos sur image locale seront ignorees
        logger.warning("cv_import photo_detector_unavailable error_type=%s", type(exc).__name__)


def _largest_face(image: Image.Image) -> Optional[_Face]:
    # Sans egalisation d'histogramme : mesuree, elle ecrase le contraste de la photo
    # sur une page presque blanche (aucun visage trouve, et un faux positif).
    import cv2
    import numpy as np

    rgb = flatten_to_rgb(image)
    ratio = min(1.0, _DETECTION_MAX_SIDE_PX / max(rgb.size))
    small = rgb if ratio == 1.0 else rgb.resize((int(rgb.width * ratio), int(rgb.height * ratio)), Image.BILINEAR)
    gray = cv2.cvtColor(np.asarray(small), cv2.COLOR_RGB2GRAY)
    minimum = max(_MIN_FACE_PX, int(min(gray.shape) * _MIN_FACE_RATIO))
    detector = _face_detector()
    with _detector_lock:  # une cascade OpenCV n'est pas garantie reentrante (2 workers d'import)
        faces = detector.detectMultiScale(
            gray, scaleFactor=_FACE_SCALE_FACTOR, minNeighbors=_FACE_MIN_NEIGHBORS, minSize=(minimum, minimum)
        )
    if not len(faces):
        return None
    x, y, width, height = max(faces, key=lambda face: int(face[2]) * int(face[3]))
    return int(x / ratio), int(y / ratio), int(width / ratio), int(height / ratio)


def _portrait_around(image: Image.Image, face: _Face) -> Image.Image:
    """L'image entiere si c'est deja un portrait, sinon un cadrage tete et epaules."""
    x, y, width, height = face
    if width >= _PORTRAIT_FACE_WIDTH_RATIO * image.width:
        return image
    center = x + width / 2
    return image.crop((
        max(0, int(center - 1.1 * width)),
        max(0, int(y - 0.8 * height)),
        min(image.width, int(center + 1.1 * width)),
        min(image.height, int(y + 2.0 * height)),
    ))


def _best_portrait(images: Iterable[Image.Image]) -> Optional[Image.Image]:
    best: Optional[Tuple[int, Image.Image, _Face]] = None
    for image in images:
        face = _largest_face(image)
        if face is not None and (best is None or face[2] * face[3] > best[0]):
            best = (face[2] * face[3], image, face)
    return _portrait_around(best[1], best[2]) if best is not None else None


def _crop_box(image: Image.Image, box: Sequence[int]) -> Image.Image:
    ymin, xmin, ymax, xmax = box
    return image.crop((
        xmin * image.width // 1000, ymin * image.height // 1000,
        xmax * image.width // 1000, ymax * image.height // 1000,
    ))


def _open_image(blob: bytes) -> Optional[Image.Image]:
    """Decode une image incorporee ; EMF/WMF exclus, taille bornee avant tout decodage."""
    try:
        image = Image.open(io.BytesIO(blob), formats=_READABLE_FORMATS)
        if image.width * image.height > settings.OCR_MAX_PAGE_PIXELS:
            return None
        image.load()
        return ImageOps.exif_transpose(image)
    except Exception:  # image tronquee ou faux positif de signature
        return None


def _render(page: "fitz.Page", clip: "fitz.Rect") -> Image.Image:
    zoom = min(_RENDER_DPI / 72, _RENDER_MAX_SIDE_PX / max(clip.width, clip.height))
    pixmap = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, colorspace=fitz.csRGB, alpha=False)
    return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)


def _pdf_page_candidates(page: "fitz.Page") -> List[Image.Image]:
    page_area = page.rect.get_area()
    candidates: List[Image.Image] = []
    full_page_rendered = False
    for info in page.get_image_info():
        rect = fitz.Rect(info["bbox"]) & page.rect
        if rect.is_empty or min(rect.width, rect.height) < _MIN_PDF_IMAGE_PT:
            continue
        if rect.get_area() >= _SCAN_IMAGE_COVERAGE * page_area:
            if not full_page_rendered:
                candidates.append(_render(page, page.rect))
                full_page_rendered = True
        else:
            # Rendu de la zone plutot que l'image brute : masque rond et rotation appliques.
            candidates.append(_render(page, rect))
    return candidates


def _from_pdf(content: bytes, ocr_document: Optional[ocr_service.OcrDocument]) -> Optional[Image.Image]:
    ocr_pages = {page.page_number: page for page in ocr_document.pages} if ocr_document else {}
    with fitz.open(stream=content, filetype="pdf") as document:
        for index in range(min(document.page_count, _MAX_PDF_PAGES)):
            page = document[index]
            ocr_page = ocr_pages.get(index + 1)
            if ocr_page is not None and ocr_page.photo_box is not None:
                return _crop_box(_render(page, page.rect), ocr_page.photo_box)
            if ocr_page is not None and ocr_page.photo_checked:
                continue  # la vision a regarde cette page : pas de photo
            portrait = _best_portrait(_pdf_page_candidates(page))
            if portrait is not None:
                return portrait
    return None


def _from_image(content: bytes, ocr_document: Optional[ocr_service.OcrDocument]) -> Optional[Image.Image]:
    image = _open_image(content)
    if image is None:
        return None
    ocr_page = ocr_document.pages[0] if ocr_document and ocr_document.pages else None
    if ocr_page is not None and ocr_page.photo_box is not None:
        return _crop_box(image, ocr_page.photo_box)
    if ocr_page is not None and ocr_page.photo_checked:
        return None
    return _best_portrait([image])


def _docx_image_blobs(content: bytes) -> List[bytes]:
    document = Document(io.BytesIO(content))
    parts = [document.part]
    for section in document.sections:
        # Une photo est parfois dans l'en-tete ; sans definition propre, rien a lire.
        if not section.header.is_linked_to_previous:
            parts.append(section.header.part)
        if not section.footer.is_linked_to_previous:
            parts.append(section.footer.part)
    blobs = {}
    for part in parts:
        for related in part.related_parts.values():
            if str(getattr(related, "content_type", "")).startswith("image/"):
                blobs[str(related.partname)] = related.blob
    return list(blobs.values())


def _from_blobs(blobs: Iterable[bytes]) -> Optional[Image.Image]:
    return _best_portrait(image for image in map(_open_image, blobs) if image is not None)


def _encode(image: Image.Image) -> Optional[bytes]:
    image = flatten_to_rgb(image)
    if min(image.size) < _MIN_SIDE_PX:
        return None
    image.thumbnail((_MAX_SIDE_PX, _MAX_SIDE_PX), Image.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=_JPEG_QUALITY)
    return buffer.getvalue()


def extract(doc_type: str, content: bytes, ocr_document: Optional[ocr_service.OcrDocument]) -> Optional[bytes]:
    """JPEG de la photo du candidat, ou None. `doc_type` : pdf, image, docx ou doc."""
    try:
        if doc_type == "pdf":
            portrait = _from_pdf(content, ocr_document)
        elif doc_type == "image":
            portrait = _from_image(content, ocr_document)
        elif doc_type == "docx":
            portrait = _from_blobs(_docx_image_blobs(content))
        elif doc_type == "doc":
            portrait = _from_blobs(legacy_doc.extract_images(content))
        else:
            portrait = None
        photo = _encode(portrait) if portrait is not None else None
    except Exception as exc:
        # Type seulement, jamais de contenu : la photo reste un bonus de l'import.
        logger.warning(
            "cv_import photo_failed error_type=%s rid=%s", type(exc).__name__, ocr_service.current_request_id()
        )
        return None
    logger.info("cv_import photo_found=%s type=%s rid=%s", photo is not None, doc_type, ocr_service.current_request_id())
    return photo
