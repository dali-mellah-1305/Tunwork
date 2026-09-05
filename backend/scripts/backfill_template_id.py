"""Backfill FACULTATIF de `template_id` sur les CV crees avant la
bibliotheque de modeles.

Non bloquant pour le fonctionnement de l'application : `Cv.from_document`
applique deja le defaut a la lecture (voir `models_mongo/cv.py`), donc aucun
CV existant n'est invalide sans ce script. Son seul interet est de permettre
de REQUETER/FILTRER les CV par `template_id` en base (agregations, futur
ecran d'administration) - operation idempotente, aucune donnee supprimee.

Usage :
    cd backend
    venv/Scripts/python.exe -m scripts.backfill_template_id
"""

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import mongo  # noqa: E402
from app.models_mongo.cv import DEFAULT_TEMPLATE_ID  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s | %(message)s")
logger = logging.getLogger("backfill_template_id")


def run() -> None:
    mongo.connect()
    try:
        db = mongo.get_database()
        result = db.cvs.update_many(
            {"template_id": {"$exists": False}}, {"$set": {"template_id": DEFAULT_TEMPLATE_ID}}
        )
        logger.info("CV mis a jour : %s (template_id=%s).", result.modified_count, DEFAULT_TEMPLATE_ID)
    finally:
        mongo.close()


if __name__ == "__main__":
    run()
