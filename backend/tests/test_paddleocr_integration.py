"""Smoke tests opt-in contre un vrai service PaddleOCR deja initialise."""

from __future__ import annotations

import json
import os
import unicodedata
from pathlib import Path

import pytest

from app.services import ocr_service


pytestmark = pytest.mark.paddleocr_integration
CORPUS = Path(__file__).parent / "fixtures" / "cv_corpus"


def _fold(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(char for char in normalized if not unicodedata.combining(char)).casefold()


@pytest.mark.skipif(
    os.getenv("RUN_PADDLEOCR_INTEGRATION") != "1",
    reason="Definir RUN_PADDLEOCR_INTEGRATION=1 apres le demarrage du service PaddleOCR (voir ocr-runtime/).",
)
@pytest.mark.parametrize("filename", [
    "fr_une_colonne_texte.pdf",
    "en_deux_colonnes_texte.pdf",
    "fr_scan_basse_resolution.pdf",
    "en_scan_multipage.pdf",
    "fr_photo_inclinee.jpg",
])
def test_real_service_extracts_synthetic_corpus(filename: str) -> None:
    manifest = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))
    path = CORPUS / filename
    document = ocr_service.extract_document(
        path.read_bytes(), "pdf" if path.suffix.lower() == ".pdf" else "image"
    )

    assert document.engine.startswith("PaddleOCR")
    assert document.pages
    assert all(block.block_id.startswith(f"p{page.page_number}:b") for page in document.pages for block in page.blocks)
    # PP-OCRv5 (defaut) fournit une confiance de reconnaissance reelle par
    # ligne : presente et bornee. VL-1.5 n'en fournit aucune.
    all_confidences = [
        block.ocr_confidence for page in document.pages for block in page.blocks if block.ocr_confidence is not None
    ]
    if document.engine == "PaddleOCR-VL-1.5":
        assert not all_confidences
    else:
        assert all_confidences
    assert all(0.0 <= confidence <= 1.0 for confidence in all_confidences)

    folded_text = _fold(document.raw_text)
    anchors = manifest["fixtures"][filename]
    matched = sum(_fold(anchor) in folded_text for anchor in anchors)
    # Une assertion semantique tolere une erreur OCR ponctuelle, sans figer le
    # texte exact produit par une version du modele.
    assert matched >= 2, f"Ancres reconnues: {matched}/{len(anchors)} dans {filename}"
