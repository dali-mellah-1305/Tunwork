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
    from app.database.billing_migration import ensure_billing_indexes
    ensure_billing_indexes(db)
    from app.database.oauth_migration import ensure_oauth_indexes
    ensure_oauth_indexes(db)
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

    # Consommation de tokens IA : les trois agregations admin commencent par un
    # $match sur une plage [debut de periode, maintenant] (voir tokens.md §5/§6).
    # Le groupement se fait sur user_id ou (provider, model) sans filtre sur ces
    # champs : un index compose n'apporterait rien ici.
    db.ai_usage.create_index([("created_at", -1)])

    # Lettres de motivation : liste d'un candidat, plus recentes d'abord (services/cover_letter_service.py).
    db.cover_letters.create_index([("user_id", 1), ("updated_at", -1)])

    # Quota de generations IA (3 / 24h glissantes, voir 3_Essaies.md) : un
    # document par essai reserve. Deux index de lecture (fenetre glissante par
    # profil, puis par appareil) et un index d'idempotence - c'est lui qui
    # empeche une double reservation pour une meme action utilisateur (meme
    # generation_id), y compris sous requetes concurrentes (voir
    # ai_quota_service.reserve_attempt).
    db.ai_generation_attempts.create_index([("user_id", 1), ("created_at", -1)])
    db.ai_generation_attempts.create_index([("device_hash", 1), ("created_at", -1)])
    db.ai_generation_attempts.create_index("generation_id", unique=True)

    # Inscriptions recentes par appareil / par IP (voir services/signup_guard.py) ;
    # expires_at les purge seul une fois la fenetre ecoulee.
    db.signup_attempts.create_index([("device_hash", 1), ("created_at", -1)])
    db.signup_attempts.create_index([("ip_hash", 1), ("created_at", -1)])
    db.signup_attempts.create_index("expires_at", expireAfterSeconds=0)

    # Jobs d'import de CV (services/cv_import_jobs.py) : lecture par proprietaire,
    # purge automatique du resultat (texte du CV compris) a expires_at.
    db.cv_import_jobs.create_index([("user_id", 1), ("created_at", -1)])
    db.cv_import_jobs.create_index("expires_at", expireAfterSeconds=0)
