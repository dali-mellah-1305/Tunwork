"""Connexion MongoDB (PyMongo, synchrone - coherent avec le reste du backend).

Un seul `MongoClient` est cree pour toute la duree de vie du process : il
gere lui-meme son pool de connexions (voir `connect()`, appele depuis le
`lifespan` de `app.main`). `get_db()` ne fait que distribuer la base a
chaque requete, sans ouvrir/fermer de connexion a chaque fois.
"""

import logging
from typing import Generator, Optional

from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.core.config import settings

logger = logging.getLogger("tunwork")

_client: Optional[MongoClient] = None


def connect() -> None:
    """Ouvre le client Mongo et verifie la connexion (appele au demarrage)."""
    global _client
    if _client is not None:
        return

    client = MongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=5000)
    try:
        client.admin.command("ping")
    except PyMongoError:
        logger.exception("Connexion MongoDB impossible.")
        client.close()
        raise

    _client = client
    _ensure_indexes(_client[settings.MONGODB_DB_NAME])
    logger.info("MongoDB connecte (base=%s).", settings.MONGODB_DB_NAME)


def close() -> None:
    """Ferme proprement le client Mongo (appele a l'arret)."""
    global _client
    if _client is not None:
        _client.close()
        _client = None


def get_client() -> MongoClient:
    if _client is None:
        connect()
    assert _client is not None
    return _client


def get_database() -> Database:
    return get_client()[settings.MONGODB_DB_NAME]


def get_db() -> Generator[Database, None, None]:
    """Dependance FastAPI : fournit la base Mongo courante."""
    yield get_database()


def _ensure_indexes(db: Database) -> None:
    """Cree les index utiles aux requetes reelles du projet (voir services concernes)."""
    db.users.create_index("email", unique=True)
    db.users.create_index("role")
    db.cvs.create_index("user_id")
    db.cvs.create_index([("user_id", 1), ("updated_at", -1)])
    # Historique : liste antichronologique par CV, et remontee de chaine
    # (parent_id) lors d'un Annuler / d'une purge.
    db.cv_versions.create_index("cv_id")
    db.cv_versions.create_index([("cv_id", 1), ("created_at", -1)])
    db.cv_versions.create_index("parent_id")

    # Offres d'emploi (scraping) : unicite de deduplication par source, et
    # requetes de listing (public + admin) - voir app/services/scraping/.
    db.job_offers.create_index([("source", 1), ("dedup_key", 1)], unique=True)
    db.job_offers.create_index([("status", 1), ("publication_date", -1)])
    db.job_offers.create_index([("category", 1)])
    db.job_offers.create_index(
        [("title", "text"), ("company_name", "text"), ("description_text", "text")]
    )

    # Executions de scraping : historique + verrou anti-concurrence par source.
    # L'index partiel garantit au plus un run "running" par source (verifie
    # avec mongomock 4.3 comme sur MongoDB reel). Le service applique en plus
    # un controle applicatif avant insertion (scraping/repository.py::start_run)
    # pour renvoyer une erreur metier lisible plutot qu'un DuplicateKeyError brut.
    db.scraping_runs.create_index([("started_at", -1)])
    db.scraping_runs.create_index(
        [("source", 1)],
        unique=True,
        partialFilterExpression={"status": "running"},
        name="uniq_running_source",
    )

    db.admin_notifications.create_index([("is_read", 1), ("created_at", -1)])
