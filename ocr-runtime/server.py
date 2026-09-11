"""Service HTTP PaddleOCR isole - runtime dedie a l'analyse OCR des CV.

Ce processus ne tourne jamais dans les workers Uvicorn du backend FastAPI
(voir backend/app/services/ocr_service.py) : il isole PaddlePaddle/PaddleOCR
dans un processus dedie, comme le faisait le precedent runtime EasyOCR.
L'instance ``PaddleOCR`` est chargee une seule fois au demarrage du
processus, jamais recreee par requete. Le contenu des documents et le texte
reconnu ne sont jamais journalises.

Pipeline retenu : PP-OCRv5 Mobile (detection + reconnaissance latine), sans
les etapes annexes (classification d'orientation de document, deroulement de
perspective UVDoc, orientation de ligne) qui ne faisaient pas partie du
pipeline precedent - voir runtime_config.yaml.

Gotcha materiel/logiciel important (voir requirements.txt pour le detail) :
sur ce poste, paddlepaddle==3.3.1 + paddleocr==3.7.0 avec l'acceleration
oneDNN par defaut echoue a l'EXECUTION (pas au chargement) avec
``NotImplementedError: ConvertPirAttribute2RuntimeAttribute not support
[...]``, quel que soit le modele de detection teste. La variable
d'environnement ``PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT=False`` ci-dessous
desactive cette acceleration et resout le probleme (verifie par une
inference reelle) ; elle DOIT rester positionnee avant le premier import de
``paddle``/``paddleocr``, faute de quoi ce reglage n'a aucun effet.
"""

from __future__ import annotations

import base64
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any, List

# Doit preceder tout import de paddle/paddleocr - voir docstring ci-dessus.
os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")

import cv2
import numpy as np
import yaml
from fastapi import FastAPI, HTTPException
from fastapi.requests import Request
from fastapi.responses import JSONResponse
from paddleocr import PaddleOCR
from pydantic import BaseModel

from preprocessing import TooManyPagesError, decode_image, preprocess, rasterize_pdf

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

# Instance unique, chargee une seule fois au demarrage du processus (voir
# README ocr-runtime : ne jamais recreer un pipeline PaddleOCR par requete).
# Les modeles officiels sont pre-telecharges par download_models.py/.ps1 dans
# le cache local de PaddleX (voir README) au lieu du cache du repository.
_ocr = PaddleOCR(
    text_detection_model_name=_config.get("det_model_name", "PP-OCRv5_mobile_det"),
    text_recognition_model_name=_config.get("rec_model_name", "latin_PP-OCRv5_mobile_rec"),
    use_doc_orientation_classify=False,
    use_doc_unwarping=False,
    use_textline_orientation=bool(_config.get("use_textline_orientation", False)),
)
# Un seul document traite a la fois, a l'image de l'ancien pipeline EasyOCR :
# PaddleOCR/PaddlePaddle n'est pas garanti thread-safe pour de l'inference
# concurrente sur CPU, et ce poste n'a de toute facon pas la memoire pour
# deux inferences simultanees.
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


def _engine_info() -> dict[str, Any]:
    import paddleocr

    return {"engine": "PaddleOCR", "version": paddleocr.__version__}


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        **_engine_info(),
        "det_model": _config.get("det_model_name", "PP-OCRv5_mobile_det"),
        "rec_model": _config.get("rec_model_name", "latin_PP-OCRv5_mobile_rec"),
        "gpu": bool(_config.get("gpu", False)),
    }


def _run_ocr(image_rgb: np.ndarray) -> List[dict[str, Any]]:
    # PaddleOCR/PaddleX attend un tableau BGR (convention OpenCV) ; le reste
    # du pipeline (preprocessing.py, rasterisation PDF) travaille en RGB.
    image_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
    results = list(_ocr.predict(image_bgr))
    if not results:
        return []

    data = results[0].json["res"]
    texts = data.get("rec_texts") or []
    scores = data.get("rec_scores") or []
    polys = data.get("rec_polys")
    if polys is None:
        polys = data.get("dt_polys") or []

    lines: List[dict[str, Any]] = []
    for text, confidence, poly in zip(texts, scores, polys):
        if not text or not text.strip():
            continue
        points = poly.tolist() if hasattr(poly, "tolist") else poly
        xs = [float(point[0]) for point in points]
        ys = [float(point[1]) for point in points]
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
        return {**_engine_info(), "errorCode": 0, "pages": []}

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
        return {**_engine_info(), "errorCode": 0, "pages": []}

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
        return {**_engine_info(), "errorCode": 0, "pages": pages}
    finally:
        _inference_slot.release()
