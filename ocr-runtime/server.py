"""Isolated PaddleOCR HTTP runtime (PP-OCRv5 by default, VL-1.5 optional); document content is never logged."""

from __future__ import annotations

import base64
import contextvars
import hmac
import logging
import math
import os
import queue
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

# oneDNN echoue a l'execution avec paddlepaddle 3.3.1 (voir pipeline.py) : doit
# preceder tout import de paddle/paddleocr.
os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")

import cv2
import numpy as np
import yaml
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.requests import Request
from fastapi.responses import JSONResponse
from pipeline import create_pipeline
from pydantic import BaseModel

from preprocessing import PageTooLargeError, TooManyPagesError, decode_image, preprocess, rasterize_pdf

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ocr_runtime")
# Le contenu des documents et le texte reconnu ne doivent jamais apparaitre
# dans les journaux (donnees personnelles d'un CV) : seuls des compteurs et
# des durees sont journalises ci-dessous.
logging.getLogger("ppocr").setLevel(logging.WARNING)

ROOT = Path(__file__).resolve().parent
_config = yaml.safe_load((ROOT / "runtime_config.yaml").read_text(encoding="utf-8"))

PDF_FILE_TYPE = 0
IMAGE_FILE_TYPE = 1

app = FastAPI(title="PaddleOCR runtime")

# Instances chargees une seule fois, au demarrage du processus (ne jamais
# recreer un pipeline PaddleOCR par requete). Une instance n'est jamais utilisee
# par deux threads a la fois (PaddlePaddle n'est pas garanti thread-safe) : avec
# page_workers > 1, chaque page en parallele emprunte sa propre instance.
_page_workers = max(1, int(_config.get("page_workers", 1)))
_engines: "queue.Queue[Any]" = queue.Queue()
for _ in range(_page_workers):
    _engines.put(create_pipeline(_config))
_engine_name = _engines.queue[0].name
# Un seul document traite a la fois : le parallelisme est entre les pages d'un
# meme document, pas entre documents (memoire et CPU de ce poste).
_inference_slot = threading.BoundedSemaphore(1)
# Vrai pendant qu'un document est en cours de traitement (expose par /health).
_busy = threading.Event()

# Identifiant de correlation "X-Request-Id" (32 hex) transmis par le backend, lie au
# contexte de la requete pour etre repris dans les logs. Jamais de contenu.
_request_id: contextvars.ContextVar[str] = contextvars.ContextVar("ocr_runtime_request_id", default="-")
_REQUEST_ID_RE = re.compile(r"^[0-9a-f]{32}$")


class OcrRequest(BaseModel):
    file: str
    fileType: int
    correctOrientation: bool = True
    # Deadline cooperative fixee par l'appelant (secondes depuis la reception) :
    # verifiee ENTRE deux pages. Une inference deja lancee ne peut pas etre
    # interrompue, le depassement maximal est donc d'une page.
    deadlineSeconds: float | None = None
    # Plafond de pages voulu par l'appelant (OCR_MAX_PAGES du backend) : la
    # valeur effective est le minimum avec `max_pages` de runtime_config.yaml,
    # pour que les deux limites ne puissent plus diverger silencieusement.
    maxPages: int | None = None


@app.exception_handler(Exception)
async def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # Ne jamais renvoyer le message d'exception brut : il peut contenir un
    # fragment du contenu traite. Seul le type est journalise.
    logger.warning("ocr_runtime unhandled_error type=%s", type(exc).__name__)
    return JSONResponse(status_code=500, content={"errorCode": 500, "errorMsg": "internal_error"})


def _engine_info() -> dict[str, Any]:
    import paddleocr

    version = "1.5" if _config.get("engine") == "vl-1.5" else str(_config.get("ppocr_rec_model", "PP-OCRv5"))
    return {"engine": _engine_name, "version": version, "libraryVersion": paddleocr.__version__}


def _health_payload() -> dict[str, Any]:
    return {
        "status": "ok",
        **_engine_info(),
        "pipeline_version": "v1.5" if _config.get("engine") == "vl-1.5" else "pp-ocr",
        "pageWorkers": _page_workers,
        "device": _config.get("device", "cpu"),
        "busy": _busy.is_set(),
        "maxPages": int(_config.get("max_pages", 5)),
        "maxInputBytes": int(_config.get("max_input_bytes", 10 * 1024 * 1024)),
    }


@app.get("/health")
def health() -> dict[str, Any]:
    return _health_payload()


@app.get("/ready")
def ready() -> dict[str, Any]:
    # Le modele est charge a l'import du module (uvicorn n'ecoute qu'apres) :
    # repondre ici signifie que le runtime est pret.
    return _health_payload()


def _run_ocr(image_rgb: np.ndarray, correct_orientation: bool) -> dict[str, Any]:
    """OCR d'une page avec une instance empruntee au pool : {width, height, lines|blocks}."""
    image_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
    engine = _engines.get()
    try:
        return engine.run(image_bgr, correct_orientation)
    finally:
        _engines.put(engine)


def _deadline_exceeded(index: int) -> HTTPException:
    logger.warning("ocr_runtime aborted reason=deadline_exceeded page=%d rid=%s", index, _request_id.get())
    return HTTPException(
        status_code=504,
        detail={"reason": "deadline_exceeded", "message": "Delai de traitement depasse."},
    )


def _require_token(x_ocr_token: str | None = Header(default=None)) -> None:
    """Authentifie l'appelant (le backend) par un secret partage `X-OCR-Token`.

    Actif seulement si `OCR_RUNTIME_TOKEN` est defini dans l'environnement du
    runtime ; sinon la seule protection est la liaison loopback (voir
    start.ps1, qui refuse toute interface non loopback sans jeton).
    """
    expected = os.environ.get("OCR_RUNTIME_TOKEN", "")
    if not expected:
        return
    if not x_ocr_token or not hmac.compare_digest(x_ocr_token.encode("utf-8"), expected.encode("utf-8")):
        raise HTTPException(status_code=401, detail={"errorCode": 401, "errorMsg": "unauthorized"})


if not os.environ.get("OCR_RUNTIME_TOKEN"):
    logger.warning("ocr_runtime sans authentification (OCR_RUNTIME_TOKEN absent) : acces loopback uniquement")


def _rejected(reason: str, message: str) -> HTTPException:
    """422 avec un code `reason` stable que le backend traduit en erreur metier.

    Le backend ne lit que `reason` (jamais `message`) : aucun contenu du
    document ne doit transiter par ces champs.
    """
    return HTTPException(status_code=422, detail={"reason": reason, "message": message})


async def _bind_request_id(x_request_id: str | None = Header(default=None)) -> None:
    # async : s'execute dans le contexte de la requete, que l'endpoint (sync,
    # threadpool) herite ensuite.
    _request_id.set(x_request_id if x_request_id and _REQUEST_ID_RE.match(x_request_id) else "-")


@app.post("/ocr", dependencies=[Depends(_require_token), Depends(_bind_request_id)])
def ocr(payload: OcrRequest) -> dict[str, Any]:
    request_started = time.monotonic()
    if payload.fileType not in (PDF_FILE_TYPE, IMAGE_FILE_TYPE):
        raise _rejected("invalid_file_type", "fileType doit valoir 0 (pdf) ou 1 (image).")
    # Limite d'entree propre au runtime (ne pas faire confiance au seul backend) :
    # verifiee sur la longueur base64, AVANT tout decodage.
    max_input_bytes = int(_config.get("max_input_bytes", 10 * 1024 * 1024))
    if len(payload.file) > math.ceil(max_input_bytes * 4 / 3) + 4:
        logger.warning("ocr_runtime rejected reason=input_too_large rid=%s", _request_id.get())
        raise HTTPException(
            status_code=413,
            detail={"reason": "input_too_large", "message": "Document trop volumineux pour ce runtime OCR."},
        )
    try:
        content = base64.b64decode(payload.file, validate=True)
    except Exception as exc:
        raise _rejected("invalid_base64", "Le contenu base64 est invalide.") from exc
    if not content:
        return {**_engine_info(), "errorCode": 0, "pages": []}

    # Slot AVANT toute allocation : une requete qui sera rejetee (429) ne doit
    # ni decoder ni rasteriser son document (jusqu'a plusieurs dizaines de Mo).
    if not _inference_slot.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="Le runtime OCR traite deja un document.")
    _busy.set()
    started = time.monotonic()
    try:
        max_pages = int(_config.get("max_pages", 5))
        if payload.maxPages is not None and payload.maxPages > 0:
            max_pages = min(max_pages, payload.maxPages)
        max_pixels = int(_config.get("max_page_pixels", 25_000_000))
        max_dimension = int(_config.get("max_page_dimension_px", 8000))
        render_started = time.monotonic()
        try:
            if payload.fileType == PDF_FILE_TYPE:
                raw_pages = rasterize_pdf(content, max_pages, max_pixels, max_dimension)
            else:
                raw_pages = [decode_image(content, max_pixels, max_dimension)]
        except PageTooLargeError as exc:
            logger.warning("ocr_runtime rejected reason=page_too_large rid=%s", _request_id.get())
            raise _rejected("page_too_large", "Pages trop grandes pour ce runtime OCR.") from exc
        except TooManyPagesError as exc:
            logger.warning(
                "ocr_runtime rejected reason=too_many_pages pages=%d rid=%s", exc.page_count, _request_id.get()
            )
            raise _rejected("too_many_pages", "Trop de pages pour ce runtime OCR.") from exc
        except Exception as exc:
            logger.warning("ocr_runtime decode_failed rid=%s", _request_id.get())
            raise _rejected("unreadable", "Document illisible ou corrompu.") from exc

        # Chronometrage par etape (duree uniquement, jamais de contenu) : journalise
        # et renvoye au backend dans `timings` pour son resume par import.
        timings = {"render_ms": int((time.monotonic() - render_started) * 1000), "preprocess_ms": 0, "ocr_ms": 0}
        if not raw_pages:
            return {**_engine_info(), "errorCode": 0, "pages": [], "timings": timings}

        def deadline_passed() -> bool:
            return (
                payload.deadlineSeconds is not None
                and time.monotonic() - request_started > payload.deadlineSeconds
            )

        def ocr_page(index: int, processed: np.ndarray) -> dict[str, Any]:
            step_started = time.monotonic()
            result = _run_ocr(processed, payload.correctOrientation)
            logger.info(
                "ocr_runtime page_done page=%d size=%dx%d ocr_ms=%d rid=%s",
                index, result["width"], result["height"], int((time.monotonic() - step_started) * 1000),
                _request_id.get(),
            )
            return {"pageNumber": index, **result}

        workers = min(_page_workers, len(raw_pages))
        pages = []
        if workers == 1:
            # Deadline cooperative verifiee ENTRE deux pages (la premiere est
            # toujours traitee ; une inference lancee ne s'interrompt pas).
            for index, raw_image in enumerate(raw_pages, start=1):
                if index > 1 and deadline_passed():
                    raise _deadline_exceeded(index)
                step_started = time.monotonic()
                processed = preprocess(raw_image, correct_orientation=payload.correctOrientation)
                timings["preprocess_ms"] += int((time.monotonic() - step_started) * 1000)
                step_started = time.monotonic()
                pages.append(ocr_page(index, processed))
                timings["ocr_ms"] += int((time.monotonic() - step_started) * 1000)
        else:
            # Pretraitement (peu couteux) d'abord, puis OCR des pages en parallele,
            # une instance de moteur par page : durees en temps reel (mur).
            step_started = time.monotonic()
            processed_pages = [preprocess(image, correct_orientation=payload.correctOrientation) for image in raw_pages]
            timings["preprocess_ms"] = int((time.monotonic() - step_started) * 1000)
            if deadline_passed():
                raise _deadline_exceeded(1)
            step_started = time.monotonic()
            # Une copie de contexte par page (rid dans les logs des threads).
            contexts = [contextvars.copy_context() for _ in processed_pages]
            with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="ocr-page") as pool:
                pages = list(pool.map(
                    lambda context, index, image: context.run(ocr_page, index, image),
                    contexts, range(1, len(processed_pages) + 1), processed_pages,
                ))
            timings["ocr_ms"] = int((time.monotonic() - step_started) * 1000)
        logger.info(
            "ocr_runtime request_done pages=%d items=%d render_ms=%d preprocess_ms=%d ocr_ms=%d ms=%d rid=%s",
            len(pages),
            sum(len(page.get("lines") or page.get("blocks") or []) for page in pages),
            timings["render_ms"],
            timings["preprocess_ms"],
            timings["ocr_ms"],
            int((time.monotonic() - started) * 1000),
            _request_id.get(),
        )
        return {**_engine_info(), "errorCode": 0, "pages": pages, "timings": timings}
    finally:
        _busy.clear()
        _inference_slot.release()
