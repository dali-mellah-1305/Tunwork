"""Fabrique unique des moteurs OCR du runtime (jamais le defaut implicite de PaddleOCR).

Deux moteurs, choisis par `engine` dans runtime_config.yaml :

- `pp-ocr` (defaut, CPU) : PP-OCRv5 detection + reconnaissance (modeles fixes,
  latin pour les accents). Renvoie des LIGNES positionnees ; le backend
  reconstruit l'ordre de lecture et les colonnes (backend/app/services/ocr_layout.py).
  Mesure sur i7-13620H, page A4 a 200 DPI : 16 a 50 s/page sur CPU (rappel des
  mots 100 % sur le corpus), contre 644 s/page pour VL-1.5.
- `vl-1.5` : PaddleOCR-VL-1.5, analyse de mise en page native (BLOCS ordonnes).
  ~56 s/page sur GPU RTX 5060 : a reserver a un deploiement GPU.

oneDNN (MKLDNN) reste desactive : avec paddlepaddle 3.3.1 il echoue a
l'execution sur ces modeles (NotImplementedError ConvertPirAttribute2RuntimeAttribute).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, List, Mapping

if TYPE_CHECKING:  # annotations seulement : le module reste importable sans numpy
    import numpy as np


class PPOCREngine:
    name = "PaddleOCR PP-OCRv5"
    output = "lines"

    def __init__(self, config: Mapping[str, Any]):
        from paddleocr import PaddleOCR

        self._use_doc_orientation = bool(config.get("use_doc_orientation_classify", True))
        self._ocr = PaddleOCR(
            text_detection_model_name=config.get("ppocr_det_model", "PP-OCRv5_mobile_det"),
            text_recognition_model_name=config.get("ppocr_rec_model", "latin_PP-OCRv5_mobile_rec"),
            device=config.get("device", "cpu"),
            enable_mkldnn=False,
            cpu_threads=int(config.get("cpu_threads", 10)),
            use_doc_orientation_classify=self._use_doc_orientation,
            # Inutiles pour des CV : pages planes (pas de redressement de courbure)
            # et lignes horizontales (pas de classifieur de lignes a 180 degres).
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )

    def run(self, image_bgr: np.ndarray, correct_orientation: bool) -> Dict[str, Any]:
        results = list(self._ocr.predict(
            image_bgr, use_doc_orientation_classify=correct_orientation and self._use_doc_orientation
        ))
        if len(results) != 1:
            raise ValueError("Unexpected number of page results")
        result = results[0]
        # Les boites se rapportent a l'image eventuellement pivotee par le
        # classifieur d'orientation : c'est sa taille qui fait foi.
        preprocessed = result.get("doc_preprocessor_res") or {}
        output_img = preprocessed.get("output_img") if isinstance(preprocessed, Mapping) else None
        height, width = (output_img if output_img is not None else image_bgr).shape[:2]
        lines: List[Dict[str, Any]] = []
        for text, score, box in zip(result["rec_texts"], result["rec_scores"], result["rec_boxes"]):
            if not isinstance(text, str) or not text.strip():
                continue
            lines.append({
                "text": text.strip(),
                "confidence": round(float(score), 4),
                "bbox": [float(value) for value in box],
            })
        return {"width": int(width), "height": int(height), "lines": lines}


class VLEngine:
    name = "PaddleOCR-VL-1.5"
    output = "blocks"

    def __init__(self, config: Mapping[str, Any]):
        from paddleocr import PaddleOCRVL

        self._use_doc_unwarping = bool(config.get("use_doc_unwarping", False))
        self._ocr = PaddleOCRVL(
            pipeline_version="v1.5",
            device=config.get("device", "cpu"),
            use_doc_orientation_classify=bool(config.get("use_doc_orientation_classify", True)),
            use_doc_unwarping=self._use_doc_unwarping,
            use_layout_detection=True,
        )

    def run(self, image_bgr: np.ndarray, correct_orientation: bool) -> Dict[str, Any]:
        results = list(self._ocr.predict(
            image_bgr,
            use_doc_orientation_classify=correct_orientation,
            use_doc_unwarping=self._use_doc_unwarping,
        ))
        if len(results) != 1:
            raise ValueError("Unexpected number of page results")
        raw_blocks = results[0].json["res"]["parsing_res_list"]
        if not isinstance(raw_blocks, list):
            raise ValueError("Invalid layout result")
        blocks = []
        for block in raw_blocks:
            text = block["block_content"]
            if not isinstance(text, str):
                raise ValueError("Invalid block content")
            if not text.strip():
                continue
            blocks.append({
                "text": text.strip(),
                "label": block.get("block_label", "text"),
                "bbox": block.get("block_bbox"),
                # VLM generation does not provide calibrated recognition scores.
                "ocrConfidence": None,
                "layoutConfidence": None,
            })
        height, width = image_bgr.shape[:2]
        return {"width": int(width), "height": int(height), "blocks": blocks}


ENGINES = {"pp-ocr": PPOCREngine, "vl-1.5": VLEngine}


def create_pipeline(config: Mapping[str, Any]):
    engine = config.get("engine", "pp-ocr")
    if engine not in ENGINES:
        raise ValueError(f"engine inconnu dans runtime_config.yaml : {engine!r} (attendu : {sorted(ENGINES)})")
    return ENGINES[engine](config)
