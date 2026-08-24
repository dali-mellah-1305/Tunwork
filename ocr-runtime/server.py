"""Service HTTP EasyOCR isole - runtime dedie a l'analyse OCR des CV.

Ce processus ne tourne jamais dans les workers Uvicorn du backend FastAPI
(voir backend/app/services/ocr_service.py) : il isole PyTorch/EasyOCR dans un
processus dedie, comme le faisait le precedent runtime PaddleOCR-VL/PaddleX.
L'instance `easyocr.Reader` est chargee une seule fois au demarrage du
processus, jamais recreee par requete. Le contenu des documents et le texte
reconnu ne sont jamais journalises.
"""

from __future__ import annotations

import base64
import logging
import threading
import time
from pathlib import Path
from typing import Any, List

import easyocr
import numpy as np
import yaml
from fastapi import FastAPI, HTTPException
from fastapi.requests import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from preprocessing import TooManyPagesError, decode_image, preprocess, rasterize_pdf

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ocr_runtime")
# Le contenu des documents et le texte reconnu ne doivent jamais apparaitre
# dans les journaux (donnees personnelles d'un CV) : seuls des compteurs et
# des durees sont journalises ci-dessous.
logging.getLogger("easyocr").setLevel(logging.WARNING)

ROOT = Path(__file__).resolve().parent
MODEL_CACHE_DIR = ROOT / ".cache" / "easyocr"
_config = yaml.safe_load((ROOT / "runtime_config.yaml").read_text(encoding="utf-8"))

PDF_FILE_TYPE = 0
IMAGE_FILE_TYPE = 1

app = FastAPI(title="EasyOCR runtime")

# Instance unique, chargee une seule fois au demarrage du processus (voir
# README ocr-runtime : ne jamais recreer un Reader par requete).
_reader = easyocr.Reader(
    _config["languages"],
    gpu=bool(_config.get("gpu", False)),
    model_storage_directory=str(MODEL_CACHE_DIR),
)
# Un seul document traite a la fois, a l'image de l'ancien pipeline PaddleX
# (PADDLE_PDX_SERVING_SERIAL_PIPELINE_CALLS) : EasyOCR/PyTorch n'est pas
# garanti thread-safe pour de l'inference concurrente sur CPU, et ce poste
# n'a de toute facon pas la memoire pour deux inferences simultanees.
_inference_slot = threading.BoundedSemaphore(1)


class OcrRequest(BaseModel):
    file: str
    fileType: int
    correctOrientation: bool = True


@app.exception_handler(Exception)
async def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # Ne jamais renvoyer le message d'exception brut : il peut contenir un
    # fragment du contenu traite. Seul le type est journalise.
    logger.warning("ocr_runtime unhandled_error type=%s", type(exc).__name__)
    return JSONResponse(status_code=500, content={"errorCode": 500, "errorMsg": "internal_error"})


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "engine": "EasyOCR",
        "version": easyocr.__version__,
        "languages": _config["languages"],
        "gpu": bool(_config.get("gpu", False)),
    }


def _run_ocr(image_rgb: np.ndarray) -> List[dict[str, Any]]:
    detections = _reader.readtext(
        image_rgb,
        detail=1,
        paragraph=False,
        decoder=_config.get("decoder", "greedy"),
        text_threshold=_config.get("text_threshold", 0.7),
        low_text=_config.get("low_text", 0.4),
        link_threshold=_config.get("link_threshold", 0.4),
        canvas_size=_config.get("canvas_size", 2560),
        mag_ratio=_config.get("mag_ratio", 1.0),
        contrast_ths=_config.get("contrast_ths", 0.1),
        adjust_contrast=_config.get("adjust_contrast", 0.5),
    )
    lines: List[dict[str, Any]] = []
    for bbox, text, confidence in detections:
        if not text or not text.strip():
            continue
        xs = [float(point[0]) for point in bbox]
        ys = [float(point[1]) for point in bbox]
        lines.append(
            {
                "text": text,
                "confidence": float(confidence),
                "bbox": [min(xs), min(ys), max(xs), max(ys)],
            }
        )
    return lines


@app.post("/ocr")
def ocr(payload: OcrRequest) -> dict[str, Any]:
    if payload.fileType not in (PDF_FILE_TYPE, IMAGE_FILE_TYPE):
        raise HTTPException(status_code=422, detail="fileType doit valoir 0 (pdf) ou 1 (image).")
    try:
        content = base64.b64decode(payload.file, validate=True)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Le contenu base64 est invalide.") from exc
    if not content:
        return {"engine": "EasyOCR", "version": easyocr.__version__, "errorCode": 0, "pages": []}

    max_pages = int(_config.get("max_pages", 5))
    try:
        if payload.fileType == PDF_FILE_TYPE:
            raw_pages = rasterize_pdf(content, max_pages)
        else:
            raw_pages = [decode_image(content)]
    except TooManyPagesError as exc:
        logger.warning("ocr_runtime rejected reason=too_many_pages pages=%d", exc.page_count)
        raise HTTPException(status_code=422, detail="Trop de pages pour ce runtime OCR.") from exc
    except Exception as exc:
        logger.warning("ocr_runtime decode_failed")
        raise HTTPException(status_code=422, detail="Document illisible ou corrompu.") from exc

    if not raw_pages:
        return {"engine": "EasyOCR", "version": easyocr.__version__, "errorCode": 0, "pages": []}

    if not _inference_slot.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="Le runtime OCR traite deja un document.")
    started = time.monotonic()
    try:
        pages = []
        for index, raw_image in enumerate(raw_pages, start=1):
            processed = preprocess(raw_image, correct_orientation=payload.correctOrientation)
            height, width = processed.shape[:2]
            lines = _run_ocr(processed)
            pages.append({"pageNumber": index, "width": width, "height": height, "lines": lines})
        logger.info(
            "ocr_runtime request_done pages=%d lines=%d ms=%d",
            len(pages),
            sum(len(page["lines"]) for page in pages),
            int((time.monotonic() - started) * 1000),
        )
        return {"engine": "EasyOCR", "version": easyocr.__version__, "errorCode": 0, "pages": pages}
    finally:
        _inference_slot.release()
