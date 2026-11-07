"""HTTP client for the isolated PaddleOCR runtime (ocr-runtime/).

Two response shapes: positioned `lines` (PP-OCRv5, default CPU engine), whose
reading order and columns are rebuilt here by ocr_layout; or native layout
`blocks` (VL-1.5 engine), kept as returned. Document content is never logged.
"""

from __future__ import annotations

import base64
import contextlib
import contextvars
import logging
import threading
import time
from dataclasses import dataclass
from typing import Any, Iterator, Mapping, Optional, Sequence, Tuple

import httpx

from app.core.config import settings
from app.services import ocr_layout, ocr_metrics, pipeline_timing

logger = logging.getLogger("tunwork.ocr")

PDF_FILE_TYPE = 0
IMAGE_FILE_TYPE = 1
_ENGINE_NAME = "PaddleOCR-VL-1.5"
# Repli utilise seulement si la reponse du runtime n'indique pas sa propre
# version (ne doit normalement jamais arriver : le runtime la rapporte
# toujours). Tenu synchronise avec ocr-runtime/requirements.txt.
_ENGINE_VERSION_FALLBACK = "1.5"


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


class OCRRejectedError(OCRError):
    """Le runtime a refuse le document (422) : probleme de document, pas d'infrastructure.

    `reason` est un code stable (`too_many_pages`, `page_too_large`, `unreadable`,
    `invalid_base64`, `invalid_file_type`, `input_too_large`, ou `unknown`). Le
    texte `message` du runtime n'est jamais lu ni recopie.
    """

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__("Le service OCR a refuse le document ({0}).".format(reason))


_KNOWN_REJECTION_REASONS = frozenset(
    {"too_many_pages", "page_too_large", "unreadable", "invalid_base64", "invalid_file_type", "input_too_large"}
)


def _rejection_reason(response: httpx.Response) -> str:
    try:
        detail = response.json().get("detail")
        reason = detail.get("reason") if isinstance(detail, Mapping) else None
    except (ValueError, AttributeError):
        return "unknown"
    return reason if isinstance(reason, str) and reason in _KNOWN_REJECTION_REASONS else "unknown"


@dataclass(frozen=True)
class OcrBlock:
    """Bloc de contenu restitue dans l'ordre de lecture reconstruit d'une page."""

    block_id: str
    order: int
    label: str
    text: str
    bbox: Optional[Tuple[float, float, float, float]] = None
    coordinate_space: str = "page_pixels"
    # No calibrated confidence is supplied by the VL runtime.
    layout_confidence: Optional[float] = None
    ocr_confidence: Optional[float] = None


@dataclass(frozen=True)
class OcrPage:
    """Page OCR normalisee."""

    page_number: int
    blocks: Tuple[OcrBlock, ...]
    width: Optional[int] = None
    height: Optional[int] = None
    # Photo d'identite vue par l'OCR par vision : (ymin, xmin, ymax, xmax) de 0 a
    # 1000, relatifs a la page. `photo_checked` distingue « regardee, aucune
    # photo » de « non regardee » (moteur local, page native).
    photo_box: Optional[Tuple[int, int, int, int]] = None
    photo_checked: bool = False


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


_expected_pages: contextvars.ContextVar[int] = contextvars.ContextVar("ocr_expected_pages", default=1)


@contextlib.contextmanager
def expected_pages(count: int) -> Iterator[None]:
    """Indique a `extract_document` le nombre de pages du PDF envoye.

    Sert a dimensionner le delai de lecture et la deadline transmise au runtime
    sans changer la signature de `extract_document` (nombreuses substitutions
    dans les tests et les appelants). Valable pour le thread/contexte courant.
    """

    token = _expected_pages.set(max(1, int(count)))
    try:
        yield
    finally:
        _expected_pages.reset(token)


def read_timeout_seconds(pages: int) -> float:
    """Delai de lecture HTTP : BASE + PER_PAGE * pages, plafonne par OCR_READ_TIMEOUT_SECONDS."""

    pages = max(1, int(pages))
    budget = settings.OCR_BASE_TIMEOUT_SECONDS + settings.OCR_PER_PAGE_TIMEOUT_SECONDS * pages
    return min(budget, settings.OCR_READ_TIMEOUT_SECONDS)


# Marge laissee au runtime pour abandonner AVANT que le backend ne coupe la connexion.
_DEADLINE_MARGIN_SECONDS = 10.0
# En dessous de ce budget restant, lancer un OCR n'a plus de sens (une page
# coute deja plusieurs secondes) : on echoue tout de suite en timeout explicite.
_MIN_USEFUL_OCR_SECONDS = 3.0


def _record_runtime_timings(payload: Mapping[str, Any], round_trip_ms: float) -> None:
    """Reporte les durees mesurees par le runtime (rendu, pretraitement, OCR).

    Le reste de l'aller-retour HTTP (base64, reseau, JSON) est compte dans
    l'etape OCR pour que la somme des etapes reste egale au temps reel.
    """

    timings = payload.get("timings")
    timings = timings if isinstance(timings, Mapping) else {}
    render_ms = _as_float(timings.get("render_ms")) or 0.0
    preprocess_ms = _as_float(timings.get("preprocess_ms")) or 0.0
    pipeline_timing.record("pdf_render", render_ms)
    pipeline_timing.record("preprocess", preprocess_ms)
    pipeline_timing.record("ocr", max(0.0, round_trip_ms - render_ms - preprocess_ms))


_request_id: contextvars.ContextVar[str] = contextvars.ContextVar("ocr_request_id", default="-")


def set_request_id(request_id: str) -> contextvars.Token:
    """Associe un identifiant de requete au contexte courant (propage par `run_in_threadpool`)."""

    return _request_id.set(request_id)


def current_request_id() -> str:
    return _request_id.get()


def _outcome_of(error: OCRError) -> str:
    # OCRBusyError herite de OCRUnavailableError : le tester en premier.
    if isinstance(error, OCRBusyError):
        return "busy"
    if isinstance(error, OCRTimeoutError):
        return "timeout"
    if isinstance(error, OCRUnavailableError):
        return "unavailable"
    if isinstance(error, OCRRejectedError):
        return "rejected"
    return "execution"


def _auth_headers() -> dict[str, str]:
    headers: dict[str, str] = {}
    if settings.OCR_SHARED_SECRET:
        headers["X-OCR-Token"] = settings.OCR_SHARED_SECRET
    rid = current_request_id()
    if rid != "-":
        headers["X-Request-Id"] = rid
    return headers


def _request_payload(content: bytes, file_type: int, read_timeout: Optional[float] = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "file": base64.b64encode(content).decode("ascii"),
        "fileType": file_type,
        # Applique a tous les documents (PDF compris) : une page scannee peut
        # etre inclinee ou pivotee independamment de son format source. Voir
        # ocr-runtime/ pour le detail du redressement effectue.
        "correctOrientation": settings.OCR_USE_DOC_ORIENTATION_CLASSIFY,
        # Le runtime applique min(son max_pages, celui-ci) : une seule limite
        # effective, pilotee par OCR_MAX_PAGES.
        "maxPages": settings.OCR_MAX_PAGES,
    }
    if read_timeout is not None:
        # Deadline cooperative : le runtime la verifie entre deux pages (une
        # inference en cours ne peut pas etre interrompue).
        payload["deadlineSeconds"] = max(1.0, read_timeout - _DEADLINE_MARGIN_SECONDS)
    return payload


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

        if "blocks" in raw_page:
            raw_blocks = raw_page["blocks"]
            if not isinstance(raw_blocks, list):
                raise OCRExecutionError("La liste des blocs OCR est invalide.")
            blocks = []
            for raw_block in raw_blocks:
                if not isinstance(raw_block, Mapping) or not isinstance(raw_block.get("text"), str):
                    raise OCRExecutionError("Un bloc OCR est invalide.")
                text = raw_block["text"].strip()
                if not text:
                    continue
                label = raw_block.get("label", "text")
                if not isinstance(label, str):
                    raise OCRExecutionError("Le type de bloc OCR est invalide.")
                ordinal = len(blocks) + 1
                blocks.append(OcrBlock(
                    block_id=f"p{page_number}:b{ordinal:02d}", order=ordinal,
                    label=label, text=text, bbox=_as_bbox(raw_block.get("bbox")),
                ))
            pages.append(OcrPage(page_number=page_number, width=width, height=height, blocks=tuple(blocks)))
            continue

        # Contrat `lines` (moteur PP-OCRv5, defaut) : ordre de lecture et colonnes
        # reconstruits a partir des positions (ocr_layout.py).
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

    raw_text = document_markdown(pages)
    version = payload.get("version")
    version = version if isinstance(version, str) and version.strip() else _ENGINE_VERSION_FALLBACK
    engine = payload.get("engine")
    engine = engine if isinstance(engine, str) and engine.strip() else _ENGINE_NAME
    return OcrDocument(engine=engine, version=version, raw_text=raw_text, pages=tuple(pages))


def document_markdown(pages: Sequence[OcrPage]) -> str:
    """Produit un texte balise, stable et exploitable par l'IA en aval.

    Partage avec l'extraction native des PDF (cv_import_service) : une page
    native et une page OCR produisent exactement le meme format de blocs.
    """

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

    # Dans un import borne (job d'import, voir pipeline_timing), on attend le
    # slot dans la limite du budget restant au lieu d'echouer immediatement :
    # deux imports simultanes sont alors mis en file plutot que rejetes.
    remaining = pipeline_timing.remaining_seconds()
    if remaining is not None and remaining <= _MIN_USEFUL_OCR_SECONDS:
        raise OCRTimeoutError("Le budget de traitement est epuise avant l'OCR.")
    acquired = (
        _inference_slots.acquire(timeout=remaining - _MIN_USEFUL_OCR_SECONDS)
        if remaining is not None
        else _inference_slots.acquire(blocking=False)
    )
    if not acquired:
        ocr_metrics.record(normalized_type, "busy", 0.0, 0, len(content))
        raise OCRBusyError("Le service OCR traite deja un autre document.")

    started = time.monotonic()
    round_trip_started = time.perf_counter()
    read_timeout = read_timeout_seconds(_expected_pages.get())
    remaining = pipeline_timing.remaining_seconds()
    if remaining is not None:
        if remaining <= _MIN_USEFUL_OCR_SECONDS:
            _inference_slots.release()
            raise OCRTimeoutError("Le budget de traitement est epuise avant l'OCR.")
        read_timeout = min(read_timeout, remaining)
    rid = current_request_id()
    outcome = "ok"
    page_total = 0
    try:
        try:
            response = _get_client().post(
                _service_endpoint(),
                json=_request_payload(
                    content, PDF_FILE_TYPE if normalized_type == "pdf" else IMAGE_FILE_TYPE, read_timeout
                ),
                headers=_auth_headers(),
                timeout=httpx.Timeout(
                    connect=settings.OCR_CONNECT_TIMEOUT_SECONDS,
                    read=read_timeout,
                    write=settings.OCR_CONNECT_TIMEOUT_SECONDS,
                    pool=settings.OCR_CONNECT_TIMEOUT_SECONDS,
                ),
            )
        except httpx.TimeoutException as exc:
            logger.warning("ocr request_failed kind=timeout rid=%s", rid)
            raise OCRTimeoutError("Le delai du service OCR a ete depasse.") from exc
        except httpx.RequestError as exc:
            logger.warning("ocr request_failed kind=unavailable rid=%s", rid)
            raise OCRUnavailableError("Le service OCR est injoignable.") from exc

        if response.status_code in {408, 504}:
            raise OCRTimeoutError("Le delai du service OCR a ete depasse.")
        if response.status_code in {409, 425, 429}:
            raise OCRBusyError("Le service OCR est occupe.")
        if response.status_code in {502, 503}:
            raise OCRUnavailableError("Le service OCR est indisponible.")
        if response.status_code in {401, 403}:
            # Mauvais secret partage : erreur de configuration, jamais de contenu.
            logger.warning("ocr request_failed kind=auth_refused status=%d rid=%s", response.status_code, rid)
            raise OCRExecutionError("Le service OCR a refuse l'authentification.")
        if response.status_code in {413, 422}:
            raise OCRRejectedError(_rejection_reason(response))
        if response.is_error:
            raise OCRExecutionError("Le service OCR a refuse le document.")

        try:
            payload = response.json()
        except ValueError as exc:
            raise OCRExecutionError("Le service OCR a renvoye une reponse illisible.") from exc
        document = _normalise_response(payload)
        page_total = len(document.pages)
        _record_runtime_timings(payload, (time.perf_counter() - round_trip_started) * 1000)
        logger.info(
            "ocr request_done type=%s pages=%d blocks=%d ms=%d rid=%s",
            normalized_type,
            page_total,
            sum(len(page.blocks) for page in document.pages),
            int((time.monotonic() - started) * 1000),
            rid,
        )
        return document
    except OCRError as exc:
        outcome = _outcome_of(exc)
        raise
    finally:
        _inference_slots.release()
        ocr_metrics.record(normalized_type, outcome, time.monotonic() - started, page_total, len(content))
        if outcome != "ok":
            # Sinon un import echoue en timeout afficherait ocr_ms=0 dans son resume.
            pipeline_timing.record("ocr", (time.perf_counter() - round_trip_started) * 1000)


# --- Sonde de sante du runtime (admin) ----------------------------------------

_HEALTH_CACHE_SECONDS = 10.0
_HEALTH_TIMEOUT_SECONDS = 2.0
_health_lock = threading.Lock()
_health_cache: Optional[Tuple[float, dict[str, Any]]] = None


def runtime_health(force: bool = False) -> dict[str, Any]:
    """Interroge `GET /health` du runtime (cache 10 s) ; ne renvoie jamais l'URL.

    Appelee uniquement par la route admin : `/api/health` public ne depend pas
    de l'OCR. Un runtime en cours de chargement (port ferme) est `reachable=False`.
    """

    global _health_cache
    now = time.monotonic()
    with _health_lock:
        if not force and _health_cache is not None and now - _health_cache[0] < _HEALTH_CACHE_SECONDS:
            return dict(_health_cache[1])

    result: dict[str, Any] = {"reachable": False, "engine": None, "version": None, "device": None, "busy": None}
    try:
        endpoint = _service_endpoint()
        base = endpoint[: -len("/ocr")] if endpoint.endswith("/ocr") else endpoint
        response = _get_client().get(f"{base}/health", headers=_auth_headers(), timeout=_HEALTH_TIMEOUT_SECONDS)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, Mapping):
                result["reachable"] = True
                for key in ("engine", "version", "device"):
                    value = data.get(key)
                    result[key] = value if isinstance(value, str) else None
                busy = data.get("busy")
                result["busy"] = busy if isinstance(busy, bool) else None
    except (httpx.RequestError, ValueError):
        pass

    with _health_lock:
        _health_cache = (time.monotonic(), dict(result))
    return result
