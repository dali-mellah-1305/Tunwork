"""Gestion des offres d'emploi : listing candidat (ACTIVE uniquement), gestion admin.

Suit les conventions de `admin_service.py`/`cv_service.py` : fonctions
prenant `db` en premier argument, pagination executee cote MongoDB, exception
metier dediee traduite en `HTTPException` par le router.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from pymongo import ReturnDocument
from pymongo.database import Database

from app.models_mongo.job_offer import ACTIVE_STATUS, EXPIRED_STATUS, JobOffer
from app.schemas.job_offer import JobOfferUpdate
from app.services.scraping.normalizer import html_to_text
from app.services.scraping.sanitize import sanitize_html


class JobOfferError(Exception):
    """Erreur metier liee aux offres d'emploi."""


class JobOfferNotFoundError(JobOfferError):
    """L'offre demandee n'existe pas (ou n'est pas active, cote public)."""


# Vue candidat multi-sources : toutes les sources sont affichees simultanement.
#
# Historique - un mecanisme `PUBLIC_SOURCE_PRIORITY` n'exposait qu'une seule
# source a la fois (la premiere de ("tunijobs", "tunisietravail", "keejob")
# ayant au moins une offre ACTIVE). Il n'existait que pour masquer des sources
# de qualite incertaine derriere TuniJobs, a une epoque ou elle etait la seule
# reellement fiable. Avec trois sources fonctionnelles, ce masquage privait les
# candidats de la majorite des offres ET de tout filtre par categorie : seule
# Keejob renseigne `category` (TuniJobs ne la publie nulle part - ni JSON-LD,
# ni cartes de listing, ni boites meta), or Keejob etait la derniere de la
# liste, donc systematiquement masquee.
#
# Decision produit tranchee le 2026-09-03, conforme a la recommandation de
# Tjob.md section 6 ("Decision produit requise - PUBLIC_SOURCE_PRIORITY",
# option 2). Les recommandations personnalisees (`job_matching.py`) n'ont
# jamais filtre par source : la vue candidat est desormais coherente avec elles.


def _search_query(search: Optional[str], fields: List[str]) -> Dict[str, Any]:
    if not search or not search.strip():
        return {}
    # re.escape : meme convention que admin_service.list_users, une recherche
    # utilisateur ne doit jamais etre interpretee comme un motif regex.
    pattern = re.escape(search.strip())
    return {"$or": [{field: {"$regex": pattern, "$options": "i"}} for field in fields]}


def list_offers_public(
    db: Database,
    page: int,
    page_size: int,
    search: Optional[str] = None,
    category: Optional[str] = None,
    location: Optional[str] = None,
    contract_type: Optional[str] = None,
) -> Tuple[List[JobOffer], int]:
    """Offres visibles des candidats : `status = ACTIVE` uniquement, jamais negociable ici.

    Toutes les sources sont exposees simultanement (voir la note en tete de
    module) : le seul filtre non negociable reste le statut.
    """
    query: Dict[str, Any] = {"status": ACTIVE_STATUS}
    query.update(_search_query(search, ["title", "company_name", "description_text"]))
    if category:
        query["category"] = category
    if location:
        query["location"] = {"$regex": re.escape(location.strip()), "$options": "i"}
    if contract_type:
        # Filtre libre cote UI (ex. "cdi") : correspondance partielle
        # insensible a la casse, meme convention que `location` ci-dessus.
        query["contract_type"] = {"$regex": re.escape(contract_type.strip()), "$options": "i"}

    total = db.job_offers.count_documents(query)
    cursor = (
        db.job_offers.find(query)
        .sort("publication_date", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return [JobOffer.from_document(document) for document in cursor], total


def get_offer_public(db: Database, offer_id: int) -> JobOffer:
    document = db.job_offers.find_one({"_id": offer_id, "status": ACTIVE_STATUS})
    if document is None:
        raise JobOfferNotFoundError(offer_id)
    return JobOffer.from_document(document)


def get_offer_for_application(db: Database, offer_id: int) -> JobOffer:
    """Offre utilisable pour une candidature : `ACTIVE` ou `EXPIRED`, jamais `INACTIVE` (masquee par un admin).

    Un candidat peut encore vouloir ecrire pour une offre dont la date limite est depassee (candidature
    spontanee a la meme entreprise) : l'interface l'en avertit, le backend ne bloque pas.
    """
    document = db.job_offers.find_one({"_id": offer_id, "status": {"$in": [ACTIVE_STATUS, EXPIRED_STATUS]}})
    if document is None:
        raise JobOfferNotFoundError(offer_id)
    return JobOffer.from_document(document)


def list_categories(db: Database) -> List[str]:
    """Categories distinctes des offres actives, jamais codees en dur (plan_scraping.md section 18).

    Toutes sources confondues, exactement comme `list_offers_public` : chaque
    categorie proposee correspond donc bien a au moins une offre listable.
    """
    query: Dict[str, Any] = {"status": ACTIVE_STATUS, "category": {"$nin": [None, ""]}}
    return sorted(db.job_offers.distinct("category", query))


def list_categories_admin(db: Database) -> List[str]:
    """Categories distinctes toutes offres confondues (tous statuts, toutes sources).

    Contrairement a `list_categories` (vue candidat), pas de restriction a
    `ACTIVE` ni a la source prioritaire : l'admin doit pouvoir filtrer sur
    n'importe quelle categorie presente en base, y compris sur des offres
    INACTIVE/EXPIRED ou issues d'une source secondaire.
    """
    return sorted(db.job_offers.distinct("category", {"category": {"$nin": [None, ""]}}))


def list_offers_admin(
    db: Database,
    page: int,
    page_size: int,
    search: Optional[str] = None,
    category: Optional[str] = None,
    source: Optional[str] = None,
    status: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> Tuple[List[JobOffer], int]:
    query: Dict[str, Any] = {}
    query.update(_search_query(search, ["title", "company_name"]))
    if category:
        query["category"] = category
    if source:
        query["source"] = source
    if status:
        query["status"] = status
    if date_from or date_to:
        # `publication_date` est stocke en ISO ("YYYY-MM-DD") : la comparaison
        # lexicographique de chaines correspond a l'ordre chronologique.
        date_range: Dict[str, str] = {}
        if date_from:
            date_range["$gte"] = date_from.isoformat()
        if date_to:
            date_range["$lte"] = date_to.isoformat()
        query["publication_date"] = date_range

    total = db.job_offers.count_documents(query)
    cursor = (
        db.job_offers.find(query)
        .sort("publication_date", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return [JobOffer.from_document(document) for document in cursor], total


def get_offer(db: Database, offer_id: int) -> JobOffer:
    document = db.job_offers.find_one({"_id": offer_id})
    if document is None:
        raise JobOfferNotFoundError(offer_id)
    return JobOffer.from_document(document)


def update_offer(db: Database, offer_id: int, payload: JobOfferUpdate) -> JobOffer:
    """Applique une edition manuelle admin : chaque champ fourni rejoint `admin_locked_fields`.

    Un scraping ulterieur ne pourra plus l'ecraser (voir
    `app/services/scraping/repository.py::upsert_offer`).
    """
    updates = payload.model_dump(mode="json", exclude_unset=True)
    if not updates:
        return get_offer(db, offer_id)

    if "description_html" in updates:
        sanitized = sanitize_html(updates["description_html"])
        updates["description_html"] = sanitized
        updates["description_text"] = html_to_text(sanitized)

    locked_field_names = list(updates.keys())
    updates["updated_at"] = datetime.now(timezone.utc)

    document = db.job_offers.find_one_and_update(
        {"_id": offer_id},
        {
            "$set": updates,
            "$addToSet": {"admin_locked_fields": {"$each": locked_field_names}},
        },
        return_document=ReturnDocument.AFTER,
    )
    if document is None:
        raise JobOfferNotFoundError(offer_id)
    return JobOffer.from_document(document)


def delete_offer(db: Database, offer_id: int) -> None:
    result = db.job_offers.delete_one({"_id": offer_id})
    if result.deleted_count == 0:
        raise JobOfferNotFoundError(offer_id)
