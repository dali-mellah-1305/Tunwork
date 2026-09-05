"""Seed idempotent du premier compte administrateur.

Cree `settings.ADMIN_EMAIL` avec le role ADMIN s'il n'existe pas encore ; si
le compte existe deja, garantit seulement son role (le mot de passe existant
n'est jamais ecrase - voir `admin_service.ensure_admin_user`). Rejouable sans
effet de bord.

Usage :
    cd backend
    venv/Scripts/python.exe -m scripts.seed_admin

Email et mot de passe sont surchargeables via ADMIN_EMAIL / ADMIN_PASSWORD
(voir .env) ; a defaut, les valeurs de developpement admin@gmail.com /
admin123 sont utilisees.
"""

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings  # noqa: E402
from app.database import mongo  # noqa: E402
from app.services import admin_service  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s | %(message)s")
logger = logging.getLogger("seed_admin")


def run() -> None:
    mongo.connect()
    try:
        db = mongo.get_database()
        user, created = admin_service.ensure_admin_user(db, settings.ADMIN_EMAIL, settings.ADMIN_PASSWORD)
        if created:
            logger.info("Administrateur cree : %s (id=%s).", user.email, user.id)
        else:
            logger.info("Administrateur deja present : %s (id=%s, role=%s).", user.email, user.id, user.role)
    finally:
        mongo.close()


if __name__ == "__main__":
    run()
