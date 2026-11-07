"""OCR par vision Gemini des pages image (scans, photos, captures, texte vectorise).

Moteur principal quand l'IA est configuree : son temps ne depend presque pas du
nombre de lignes, contrairement a PP-OCRv5 sur CPU, et il lit l'arabe, les
maquettes graphiques et le manuscrit lisible. Toute panne leve `VisionOcrError` :
cv_import_service bascule alors sur le runtime local (ocr_service).

Le resultat a la meme forme qu'un OCR local (`OcrDocument`, blocs `pN:bNN`) : la
structuration et la validation de provenance en aval ne changent pas. Les
pages sont envoyees une a une, en parallele, reencodees en JPEG : taille bornee
et metadonnees EXIF retirees (position GPS d'une photo de telephone).
Ni l'image ni le texte reconnu ne sont journalises.
"""

from __future__ import annotations

import contextvars
import io
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any, List, Optional, Tuple

import fitz  # PyMuPDF
from PIL import Image, ImageOps

from app.core.config import settings
from app.services import ocr_service, pipeline_timing
from app.services.ai import service as ai_service

logger = logging.getLogger("tunwork.ocr")

ENGINE_NAME = "Gemini Vision"
_RENDER_DPI = 200
# Grand cote envoye au modele : un A4 a 200 DPI tient dedans, sans perte utile.
_MAX_SIDE_PX = 2400
_JPEG_QUALITY = 85
_BLOCK_LABELS = {"heading", "text"}
# Une photo d'identite occupe de 0,2 % a 40 % de la page, sans format extreme.
_PHOTO_MIN_AREA = 0.002
_PHOTO_MAX_AREA = 0.4
_PHOTO_MIN_RATIO = 0.4
_PHOTO_MAX_RATIO = 2.0

_Page = Tuple[bytes, int, int]  # JPEG, largeur, hauteur


class VisionOcrError(Exception):
    """Transcription impossible : l'appelant bascule sur le moteur local."""


def is_enabled() -> bool:
    return settings.OCR_VISION_ENABLED and ai_service.is_configured()


def flatten_to_rgb(image: Image.Image) -> Image.Image:
    if image.mode in ("RGBA", "LA", "P"):
        # Fond blanc : une convert("RGB") directe rend le transparent en noir.
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def _encode(image: Image.Image) -> _Page:
    image = flatten_to_rgb(ImageOps.exif_transpose(image))
    image.thumbnail((_MAX_SIDE_PX, _MAX_SIDE_PX), Image.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=_JPEG_QUALITY)
    return buffer.getvalue(), image.width, image.height


def _render_pdf(content: bytes) -> List[_Page]:
    pages: List[_Page] = []
    with fitz.open(stream=content, filetype="pdf") as document:
        for page in document:
            zoom = min(_RENDER_DPI / 72, _MAX_SIDE_PX / max(page.rect.width, page.rect.height))
            pixmap = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csRGB, alpha=False)
            pages.append(_encode(Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)))
    return pages


def _render_image(content: bytes) -> List[_Page]:
    with Image.open(io.BytesIO(content)) as image:
        return [_encode(image)]


def _valid_photo_box(raw: Any, width: int, height: int) -> Optional[Tuple[int, int, int, int]]:
    """Boite de photo annoncee par le modele, ecartee si elle ne ressemble pas a une photo de CV."""
    if not isinstance(raw, (list, tuple)) or len(raw) != 4:
        return None
    if not all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in raw):
        return None
    ymin, xmin, ymax, xmax = (int(value) for value in raw)
    if not (0 <= ymin < ymax <= 1000 and 0 <= xmin < xmax <= 1000):
        return None
    area = (ymax - ymin) * (xmax - xmin) / 1_000_000
    ratio = ((xmax - xmin) * width) / ((ymax - ymin) * height)
    if not (_PHOTO_MIN_AREA <= area <= _PHOTO_MAX_AREA and _PHOTO_MIN_RATIO <= ratio <= _PHOTO_MAX_RATIO):
        return None
    return ymin, xmin, ymax, xmax


def _transcribe(page_number: int, page: _Page) -> Tuple[ocr_service.OcrPage, str]:
    image_jpeg, width, height = page
    raw_blocks, raw_photo_box, model = ai_service.transcribe_page_image(image_jpeg)
    blocks: List[ocr_service.OcrBlock] = []
    for raw_block in raw_blocks:
        text = raw_block["text"].strip()
        if not text:
            continue
        ordinal = len(blocks) + 1
        label = raw_block.get("label")
        blocks.append(ocr_service.OcrBlock(
            block_id=f"p{page_number}:b{ordinal:02d}",
            order=ordinal,
            label=label if label in _BLOCK_LABELS else "text",
            text=text,
        ))
    ocr_page = ocr_service.OcrPage(
        page_number=page_number,
        blocks=tuple(blocks),
        width=width,
        height=height,
        photo_box=_valid_photo_box(raw_photo_box, width, height),
        photo_checked=True,
    )
    return ocr_page, model


def extract_document(content: bytes, file_type: str) -> ocr_service.OcrDocument:
    """Transcrit un PDF ou une image ; leve `VisionOcrError` en cas de panne ou de resultat vide."""
    try:
        with pipeline_timing.stage("pdf_render" if file_type == "pdf" else "preprocess"):
            pages = _render_pdf(content) if file_type == "pdf" else _render_image(content)
    except Exception as exc:  # document que seul le moteur local saura peut-etre lire
        raise VisionOcrError("render_failed") from exc
    if not pages:
        raise VisionOcrError("no_page")

    # Une copie de contexte par page : budget global et suivi des tokens dans les threads.
    contexts = [contextvars.copy_context() for _ in pages]
    try:
        with pipeline_timing.stage("ocr"), ThreadPoolExecutor(
            max_workers=max(1, min(settings.OCR_VISION_PAGE_WORKERS, len(pages))), thread_name_prefix="ocr-vision"
        ) as pool:
            results = list(pool.map(
                lambda context, number, page: context.run(_transcribe, number, page),
                contexts, range(1, len(pages) + 1), pages,
            ))
    except ai_service.AIError as exc:
        raise VisionOcrError(type(exc).__name__) from exc

    ocr_pages = tuple(page for page, _model in results)
    raw_text = ocr_service.document_markdown(ocr_pages)
    if not raw_text:
        raise VisionOcrError("empty")
    logger.info(
        "ocr vision_done pages=%d blocks=%d model=%s rid=%s",
        len(ocr_pages), sum(len(page.blocks) for page in ocr_pages), results[0][1], ocr_service.current_request_id(),
    )
    return ocr_service.OcrDocument(engine=ENGINE_NAME, version=results[0][1], raw_text=raw_text, pages=ocr_pages)
