"""Pre-telecharge les modeles PaddleOCR dans le cache local de PaddleX.

Optionnel : `server.py` telecharge de toute facon les modeles au demarrage
s'ils sont absents (dans `~/.paddlex/official_models`, gere par PaddleX -
pas un dossier de ce repository). Executer ce script separement rend un
echec de telechargement visible avant de lancer le serveur, et evite que la
premiere requete HTTP paie ce delai.
"""

from __future__ import annotations

import os
from pathlib import Path

# Doit preceder l'import de paddleocr - voir server.py pour le detail du
# probleme materiel/logiciel que ce reglage contourne sur ce poste.
os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")

import yaml
from paddleocr import PaddleOCR

ROOT = Path(__file__).resolve().parent


def main() -> None:
    config = yaml.safe_load((ROOT / "runtime_config.yaml").read_text(encoding="utf-8"))
    det_model = config.get("det_model_name", "PP-OCRv5_mobile_det")
    rec_model = config.get("rec_model_name", "latin_PP-OCRv5_mobile_rec")
    print(f"Telechargement des modeles PaddleOCR ({det_model}, {rec_model})...")
    PaddleOCR(
        text_detection_model_name=det_model,
        text_recognition_model_name=rec_model,
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=bool(config.get("use_textline_orientation", False)),
    )
    print("Modeles PaddleOCR prets.")


if __name__ == "__main__":
    main()
