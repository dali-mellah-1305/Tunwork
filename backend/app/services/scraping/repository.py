"""Persistance des offres et des executions de scraping (PyMongo direct, comme les autres services).

Deux responsabilites distinctes :
- `upsert_offer` : classe et persiste UNE offre normalisee (new/updated/unchanged) ;
- le reste : cycle de vie d'un `ScrapingRun` (demarrage avec verrou anti-
  concurrence, progression, cloture, historique).
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from pymongo import ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.models_mongo.counters import next_id
from app.models_mongo.job_offer import ACTIVE_STATUS, EXPIRED_STATUS, JobOffer
from app.models_mongo.scraping_run import STATUS_RUNNING, ScrapingRun
from app.services.scraping.dedup import compute_dedup_key

OUTCOME_NEW = "new"
OUTCOME_UPDATED = "updated"
OUTCOME_UNCHANGED = "unchanged"

# Champs synchronises depuis la source a chaque scraping, sauf s'ils figurent
# dans `admin_locked_fields` de l'offre existante (edition manuelle protegee -
# voir plan_scraping.md section 7).
_SYNCED_FIELDS = (
    "title", "company_name", "description_html", "description_text", "category",
    "location", "contract_type", "experience_level", "education_level", "skills",
    "publication_date", "expiration_date", "source_url", "source_reference", "external_id",
)


class ScrapingRepositoryError(Exception):
    """Erreur de persistance liee au scraping."""


class RunAlreadyActiveError(ScrapingRepositoryError):
    """Un run est deja en cours pour cette source (voir plan_scraping.md section 23)."""

    def __init__(self, active_run: Optional[ScrapingRun]) -> None:
        super().__init__("Un scraping est deja en cours pour cette source.")
        self.active_run = active_run


def _storage_value(key: str, value: Any) -> Any:
    """Convertit une valeur normalisee vers son format de stockage Mongo (voir JobOffer.to_document)."""
    if key in ("publication_date", "expiration_date") and isinstance(value, date):
        return value.isoformat()
    return value


def upsert_offer(db: Database, normalized: Dict[str, Any], now: Optional[datetime] = None) -> Tuple[JobOffer, str]:
    """Insere ou met a jour une offre normalisee. Retourne `(offre, outcome)`.

    `outcome` est `"new"`, `"updated"` ou `"unchanged"`. La distinction avec
    `"duplicate"` (meme offre rencontree deux fois DANS le meme run, ex.
    chevauchement de pagination) est de la responsabilite de l'appelant
    (`runner.ScrapingService`), qui suit les cles deja vues durant le run.
    """
    now = now or datetime.now(timezone.utc)
    dedup_key = compute_dedup_key(normalized)
    source = normalized["source"]

    existing = db.job_offers.find_one({"source": source, "dedup_key": dedup_key})

    if existing is None:
        document = {
            "_id": next_id(db, "job_offers"),
            "title": normalized["title"],
            "company_name": normalized.get("company_name"),
            "description_html": normalized.get("description_html"),
            "description_text": normalized.get("description_text"),
            "category": normalized.get("category"),
            "location": normalized.get("location"),
            "contract_type": normalized.get("contract_type"),
            "experience_level": normalized.get("experience_level"),
            "education_level": normalized.get("education_level"),
            "skills": normalized.get("skills", []),
            "publication_date": _storage_value("publication_date", normalized.get("publication_date")),
            "expiration_date": _storage_value("expiration_date", normalized.get("expiration_date")),
            "source": source,
            "source_url": normalized["source_url"],
            "source_reference": normalized.get("source_reference"),
            "external_id": normalized.get("external_id"),
            "dedup_key": dedup_key,
            "status": ACTIVE_STATUS,
            "admin_locked_fields": [],
            "last_seen_at": now,
            "scraped_at": now,
            "created_at": now,
            "updated_at": now,
        }
        try:
            db.job_offers.insert_one(document)
        except DuplicateKeyError:
            # Course entre deux offres normalisees vers la meme cle pendant le
            # meme run (rare, ex. deux pages de listing se chevauchant) :
            # l'index unique (source, dedup_key) a tranche, on relit et on
            # bascule sur le chemin de mise a jour ci-dessous.
            existing = db.job_offers.find_one({"source": source, "dedup_key": dedup_key})
        else:
            return JobOffer.from_document(document), OUTCOME_NEW

    assert existing is not None
    locked_fields = set(existing.get("admin_locked_fields", []))
    updates: Dict[str, Any] = {}
    changed = False
    for field_name in _SYNCED_FIELDS:
        if field_name in locked_fields:
            continue
        new_value = _storage_value(field_name, normalized.get(field_name))
        if existing.get(field_name) != new_value:
            updates[field_name] = new_value
            changed = True

    updates["last_seen_at"] = now
    if changed:
        updates["scraped_at"] = now
        updates["updated_at"] = now

    document = db.job_offers.find_one_and_update(
        {"_id": existing["_id"]},
        {"$set": updates},
        return_document=ReturnDocument.AFTER,
    )
    return JobOffer.from_document(document), (OUTCOME_UPDATED if changed else OUTCOME_UNCHANGED)


def expire_outdated_offers(db: Database, source: Optional[str] = None) -> int:
    """Bascule en `EXPIRED` les offres `ACTIVE` dont la date d'expiration est passee.

    Seule regle d'expiration automatique du projet (plan_scraping.md section 18) :
    une offre simplement absente d'un scraping n'est JAMAIS expiree - seule une
    date d'expiration explicitement fournie par la source (`validThrough` du
    JSON-LD) et depassee declenche la bascule. Une offre dont un administrateur
    a fige le `status` a la main est laissee intacte, comme partout ailleurs
    (voir `admin_locked_fields` dans `upsert_offer`).

    `expiration_date` est stockee en ISO ("YYYY-MM-DD") : la comparaison
    lexicographique de chaines correspond a l'ordre chronologique.
    """
    query: Dict[str, Any] = {
        "status": ACTIVE_STATUS,
        "expiration_date": {"$ne": None, "$lt": date.today().isoformat()},
        "admin_locked_fields": {"$ne": "status"},
    }
    if source:
        query["source"] = source

    result = db.job_offers.update_many(
        query,
        {"$set": {"status": EXPIRED_STATUS, "updated_at": datetime.now(timezone.utc)}},
    )
    return result.modified_count


def start_run(
    db: Database,
    source: str,
    period_mode: str,
    requested_start_date: Optional[date],
    requested_end_date: Optional[date],
    created_by: int,
) -> ScrapingRun:
    """Demarre un run, en refusant s'il en existe deja un actif pour cette source.

    Double garde : controle applicatif immediat (message d'erreur clair) puis
    index partiel unique cote base (garantie reelle contre une course entre
    deux requetes admin simultanees).
    """
    active = db.scraping_runs.find_one({"source": source, "status": STATUS_RUNNING})
    if active is not None:
        raise RunAlreadyActiveError(ScrapingRun.from_document(active))

    now = datetime.now(timezone.utc)
    document = {
        "_id": next_id(db, "scraping_runs"),
        "source": source,
        "status": STATUS_RUNNING,
        "started_at": now,
        "finished_at": None,
        "period_mode": period_mode,
        "requested_start_date": requested_start_date.isoformat() if requested_start_date else None,
        "requested_end_date": requested_end_date.isoformat() if requested_end_date else None,
        "pages_processed": 0,
        "offers_found": 0,
        "offers_created": 0,
        "offers_updated": 0,
        "offers_unchanged": 0,
        "duplicates_found": 0,
        "offers_failed": 0,
        "offers_out_of_range": 0,
        "error_count": 0,
        "last_error": None,
        "errors_sample": [],
        "created_by": created_by,
    }
    try:
        db.scraping_runs.insert_one(document)
    except DuplicateKeyError as exc:
        current = db.scraping_runs.find_one({"source": source, "status": STATUS_RUNNING})
        raise RunAlreadyActiveError(ScrapingRun.from_document(current) if current else None) from exc
    return ScrapingRun.from_document(document)


def increment_run_counters(db: Database, run_id: int, **deltas: int) -> None:
    if not deltas:
        return
    db.scraping_runs.update_one({"_id": run_id}, {"$inc": deltas})


def append_run_error(db: Database, run_id: int, message: str, *, max_samples: int = 20) -> None:
    """Ajoute un message d'erreur lisible a l'echantillon du run et incremente le compteur."""
    db.scraping_runs.update_one(
        {"_id": run_id},
        {
            "$inc": {"error_count": 1},
            "$set": {"last_error": message},
            "$push": {"errors_sample": {"$each": [message], "$slice": -max_samples}},
        },
    )


def finish_run(db: Database, run_id: int, status: str) -> ScrapingRun:
    now = datetime.now(timezone.utc)
    document = db.scraping_runs.find_one_and_update(
        {"_id": run_id},
        {"$set": {"status": status, "finished_at": now}},
        return_document=ReturnDocument.AFTER,
    )
    return ScrapingRun.from_document(document)


def get_run(db: Database, run_id: int) -> Optional[ScrapingRun]:
    document = db.scraping_runs.find_one({"_id": run_id})
    return ScrapingRun.from_document(document) if document else None


def get_active_run(db: Database, source: Optional[str] = None) -> Optional[ScrapingRun]:
    query: Dict[str, Any] = {"status": STATUS_RUNNING}
    if source:
        query["source"] = source
    document = db.scraping_runs.find_one(query)
    return ScrapingRun.from_document(document) if document else None


def list_runs(
    db: Database, page: int, page_size: int, source: Optional[str] = None
) -> Tuple[List[ScrapingRun], int]:
    query: Dict[str, Any] = {}
    if source:
        query["source"] = source
    total = db.scraping_runs.count_documents(query)
    cursor = (
        db.scraping_runs.find(query)
        .sort("started_at", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return [ScrapingRun.from_document(document) for document in cursor], total


def reset_orphaned_running_runs(db: Database) -> int:
    """Marque `failed` tout run reste `running` (crash serveur pendant un scraping).

    Appele au demarrage de l'application (voir `app/main.py`) : sans cela, le
    verrou anti-concurrence par source resterait bloque indefiniment apres un
    redemarrage.
    """
    now = datetime.now(timezone.utc)
    result = db.scraping_runs.update_many(
        {"status": STATUS_RUNNING},
        {
            "$set": {
                "status": "failed",
                "finished_at": now,
                "last_error": "Interrompu par un redemarrage du serveur.",
            }
        },
    )
    return result.modified_count
