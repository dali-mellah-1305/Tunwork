"""Client HTTP du service PaddleOCR.

Le modele OCR vit dans un processus Python dedie (voir ``ocr-runtime/``). Le
backend n'importe donc jamais PaddlePaddle/PaddleOCR : il envoie le PDF ou
l'image au point d'entree du runtime ``POST /ocr`` et normalise la reponse
dans un contrat interne stable (``OcrDocument``/``OcrPage``/``OcrBlock``).
PaddleOCR (pipeline PP-OCRv5 Mobile : detection + reconnaissance ligne par
ligne) ne fait pas d'analyse de mise en page/paragraphe : il renvoie des
lignes de texte positionnees, sans regroupement en blocs ni ordre de lecture
au-dela de l'ordre de detection. Cette reconstruction est faite ici par
``ocr_layout.reconstruct_blocks`` a partir des seules coordonnees. Le contenu
du document n'est jamais journalise.
"""

from __future__ import annotations

import base64
import logging
import threading
import time
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional, Sequence, Tuple

import httpx

from app.core.config import settings
from app.services import ocr_layout

logger = logging.getLogger("tunwork.ocr")

PDF_FILE_TYPE = 0
IMAGE_FILE_TYPE = 1
_ENGINE_NAME = "PaddleOCR"
# Repli utilise seulement si la reponse du runtime n'indique pas sa propre
# version (ne doit normalement jamais arriver : le runtime la rapporte
# toujours). Tenu synchronise avec ocr-runtime/requirements.txt.
_ENGINE_VERSION_FALLBACK = "3.7.0"


class OCRError(Exception):
    """Erreur generique du service OCR."""


class OCRUnavailableError(OCRError):
    """Le service PaddleOCR est injoignable ou temporairement indisponible."""


class OCRBusyError(OCRUnavailableError):
    """L'unique emplacement d'inference est deja utilise."""


class OCRTimeoutError(OCRError):
    """Le service a depasse le delai de traitement autorise."""


class OCRExecutionError(OCRError):
    """Le service a repondu, mais le traitement ou sa reponse est invalide."""


@dataclass(frozen=True)
class OcrBlock:
    """Bloc de contenu restitue dans l'ordre de lecture reconstruit d'une page."""

    block_id: str
    order: int
    label: str
    text: str
    bbox: Optional[Tuple[float, float, float, float]] = None
    coordinate_space: str = "page_pixels"
    # PaddleOCR (PP-OCRv5 Mobile) n'effectue aucune detection de mise en page
    # dediee : aucun score de layout n'existe pour un bloc reconstruit. Reste
    # explicitement absent plutot que de reutiliser a tort une autre valeur.
    layout_confidence: Optional[float] = None
    # PaddleOCR documente une confiance de reconnaissance par ligne detectee :
    # moyenne des lignes qui composent le bloc.
    ocr_confidence: Optional[float] = None


@dataclass(frozen=True)
class OcrPage:
    """Page OCR normalisee."""

    page_number: int
    blocks: Tuple[OcrBlock, ...]
    width: Optional[int] = None
    height: Optional[int] = None


@dataclass(frozen=True)
class OcrDocument:
    """Document OCR normalise, independant de la forme JSON du runtime."""

    engine: str
    version: str
    raw_text: str
    pages: Tuple[OcrPage, ...]

    def get_block(self, block_id: str) -> Optional[OcrBlock]:
        """Recherche un bloc par son identifiant stable ``pN:bNN``."""

        for page in self.pages:
            for block in page.blocks:
                if block.block_id == block_id:
                    return block
        return None


_client: Optional[httpx.Client] = None
_client_lock = threading.Lock()
_inference_slots = threading.BoundedSemaphore(max(1, settings.OCR_MAX_CONCURRENCY))


def _service_endpoint() -> str:
    base_url = settings.OCR_SERVICE_URL.rstrip("/")
    if base_url.endswith("/ocr"):
        return base_url
    return f"{base_url}/ocr"


def _get_client() -> httpx.Client:
    """Retourne un client partage; ``httpx.Client`` est thread-safe."""

    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                timeout = httpx.Timeout(
                    connect=settings.OCR_CONNECT_TIMEOUT_SECONDS,
                    read=settings.OCR_READ_TIMEOUT_SECONDS,
                    write=settings.OCR_CONNECT_TIMEOUT_SECONDS,
                    pool=settings.OCR_CONNECT_TIMEOUT_SECONDS,
                )
                _client = httpx.Client(timeout=timeout)
    return _client


def close_client() -> None:
    """Ferme le client partage (utile au shutdown et dans les tests)."""

    global _client
    with _client_lock:
        client, _client = _client, None
    if client is not None:
        client.close()


def _request_payload(content: bytes, file_type: int) -> dict[str, Any]:
    return {
        "file": base64.b64encode(content).decode("ascii"),
        "fileType": file_type,
        # Applique a tous les documents (PDF compris) : une page scannee peut
        # etre inclinee ou pivotee independamment de son format source. Voir
        # ocr-runtime/ pour le detail du redressement effectue.
        "correctOrientation": settings.OCR_USE_DOC_ORIENTATION_CLASSIFY,
    }


def _as_float(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_int(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_bbox(value: Any) -> Optional[Tuple[float, float, float, float]]:
    if (
        not isinstance(value, Sequence)
        or isinstance(value, (str, bytes))
        or len(value) != 4
    ):
        return None
    parsed = [_as_float(item) for item in value]
    if any(item is None for item in parsed):
        return None
    x0, y0, x1, y1 = parsed
    return (x0, y0, x1, y1)


def _parse_lines(raw_lines: Any) -> list[ocr_layout.OcrLine]:
    if not isinstance(raw_lines, Sequence) or isinstance(raw_lines, (str, bytes)):
        raise OCRExecutionError("La liste des lignes OCR est invalide.")

    lines: list[ocr_layout.OcrLine] = []
    for raw_line in raw_lines:
        if not isinstance(raw_line, Mapping):
            raise OCRExecutionError("Une ligne OCR est invalide.")
        text = raw_line.get("text")
        bbox = _as_bbox(raw_line.get("bbox"))
        if not isinstance(text, str) or not text.strip() or bbox is None:
            continue
        lines.append(
            ocr_layout.OcrLine(
                text=text.strip(),
                confidence=_as_float(raw_line.get("confidence")),
                bbox=bbox,
            )
        )
    return lines


def _normalise_response(payload: Any) -> OcrDocument:
    if not isinstance(payload, Mapping):
        raise OCRExecutionError("Le service OCR a renvoye un JSON invalide.")

    error_code = payload.get("errorCode")
    if error_code not in (None, 0, "0"):
        # Ne pas recopier ``errorMsg`` : un serveur peut y inclure une partie
        # de l'entree qui contiendrait des donnees personnelles.
        raise OCRExecutionError("Le service OCR a signale un echec de traitement.")

    raw_pages = payload.get("pages")
    if raw_pages is None:
        raw_pages = []
    if not isinstance(raw_pages, Sequence) or isinstance(raw_pages, (str, bytes)):
        raise OCRExecutionError("La reponse OCR ne contient pas de resultats de pages.")
    if len(raw_pages) > settings.OCR_MAX_PAGES:
        raise OCRExecutionError("Le service OCR a renvoye trop de pages.")

    pages: list[OcrPage] = []
    for fallback_index, raw_page in enumerate(raw_pages, start=1):
        if not isinstance(raw_page, Mapping):
            raise OCRExecutionError("Une page OCR est invalide.")
        page_number = _as_int(raw_page.get("pageNumber")) or fallback_index
        width = _as_int(raw_page.get("width"))
        height = _as_int(raw_page.get("height"))

        lines = _parse_lines(raw_page.get("lines") or [])
        layout_blocks = ocr_layout.reconstruct_blocks(lines, float(width or 0))

        blocks: list[OcrBlock] = []
        for ordinal, layout_block in enumerate(layout_blocks, start=1):
            blocks.append(
                OcrBlock(
                    block_id=f"p{page_number}:b{ordinal:02d}",
                    order=ordinal,
                    label="heading" if layout_block.is_heading else "text",
                    text=layout_block.text,
                    bbox=layout_block.bbox,
                    ocr_confidence=layout_block.ocr_confidence,
                )
            )
        pages.append(OcrPage(page_number=page_number, width=width, height=height, blocks=tuple(blocks)))

    raw_text = _document_markdown(pages)
    version = payload.get("version")
    version = version if isinstance(version, str) and version.strip() else _ENGINE_VERSION_FALLBACK
    return OcrDocument(engine=_ENGINE_NAME, version=version, raw_text=raw_text, pages=tuple(pages))


def _document_markdown(pages: Sequence[OcrPage]) -> str:
    """Produit un texte balise, stable et exploitable par l'IA en aval."""

    page_parts: list[str] = []
    for page in pages:
        block_parts = [
            f"[{block.block_id}|label={block.label}]\n{block.text}"
            for block in page.blocks
            if block.text
        ]
        if block_parts:
            page_parts.append(f"<!-- page:{page.page_number} -->\n" + "\n\n".join(block_parts))
    return "\n\n---\n\n".join(page_parts).strip()


def extract_document(content: bytes, file_type: str) -> OcrDocument:
    """Analyse un PDF ou une image brute avec le pipeline PaddleOCR complet."""

    normalized_type = file_type.lower().strip()
    if normalized_type not in {"pdf", "image"}:
        raise ValueError("file_type doit valoir 'pdf' ou 'image'.")
    if not content:
        return OcrDocument(engine=_ENGINE_NAME, version=_ENGINE_VERSION_FALLBACK, raw_text="", pages=())

    if not _inference_slots.acquire(blocking=False):
        raise OCRBusyError("Le service OCR traite deja un autre document.")

    started = time.monotonic()
    try:
        try:
            response = _get_client().post(
                _service_endpoint(),
                json=_request_payload(content, PDF_FILE_TYPE if normalized_type == "pdf" else IMAGE_FILE_TYPE),
            )
        except httpx.TimeoutException as exc:
            logger.warning("ocr request_failed kind=timeout")
            raise OCRTimeoutError("Le delai du service OCR a ete depasse.") from exc
        except httpx.RequestError as exc:
            logger.warning("ocr request_failed kind=unavailable")
            raise OCRUnavailableError("Le service OCR est injoignable.") from exc

        if response.status_code in {408, 504}:
            raise OCRTimeoutError("Le delai du service OCR a ete depasse.")
        if response.status_code in {409, 425, 429}:
            raise OCRBusyError("Le service OCR est occupe.")
        if response.status_code in {502, 503}:
            raise OCRUnavailableError("Le service OCR est indisponible.")
        if response.is_error:
            raise OCRExecutionError("Le service OCR a refuse le document.")

        try:
            payload = response.json()
        except ValueError as exc:
            raise OCRExecutionError("Le service OCR a renvoye une reponse illisible.") from exc
        document = _normalise_response(payload)
        logger.info(
            "ocr request_done type=%s pages=%d blocks=%d ms=%d",
            normalized_type,
            len(document.pages),
            sum(len(page.blocks) for page in document.pages),
            int((time.monotonic() - started) * 1000),
        )
        return document
    finally:
        _inference_slots.release()


def extract_text_from_images(images: Iterable[bytes]) -> str:
    """Facade texte retrocompatible pour les anciens consommateurs/tests."""

    documents = [extract_document(image, "image") for image in images]
    return "\n\n---\n\n".join(document.raw_text for document in documents if document.raw_text).strip()
