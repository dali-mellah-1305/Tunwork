"""Pre-telecharge les modeles EasyOCR dans le cache local du runtime.

Optionnel : `server.py` telecharge de toute facon les modeles au demarrage
s'ils sont absents. Executer ce script separement rend un echec de
telechargement visible avant de lancer le serveur, et evite que la premiere
requete HTTP paie ce delai.
"""

from __future__ import annotations

from pathlib import Path

import easyocr
import yaml

ROOT = Path(__file__).resolve().parent
MODEL_CACHE_DIR = ROOT / ".cache" / "easyocr"


def main() -> None:
    config = yaml.safe_load((ROOT / "runtime_config.yaml").read_text(encoding="utf-8"))
    MODEL_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    languages = config["languages"]
    print(f"Telechargement des modeles EasyOCR ({', '.join(languages)})...")
    easyocr.Reader(languages, gpu=config.get("gpu", False), model_storage_directory=str(MODEL_CACHE_DIR))
    print("Modeles EasyOCR prets.")


if __name__ == "__main__":
    main()
