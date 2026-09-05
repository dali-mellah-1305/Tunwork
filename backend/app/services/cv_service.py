"""Logique metier du CV : CRUD, duplication, score de completude.

Les routes restent fines : toute la logique est centralisee ici, comme pour
`auth_service`.
"""

import copy
from datetime import datetime, timezone
from typing import List, Optional

from pymongo import ReturnDocument
from pymongo.database import Database

from app.models_mongo.counters import next_id
from app.models_mongo.cv import DEFAULT_TEMPLATE_ID, Cv
from app.schemas.cv import DEFAULT_SECTIONS_ORDER, CvCreate, CvListItem, CvRead, CvUpdate, DesignSettings

COMPLETENESS_WEIGHTS = {
    "contact": 15,
    "headline": 10,
    "summary": 15,
    "experiences": 20,
    "education": 15,
    "skills": 15,
    "languages": 10,
}


class CvError(Exception):
    """Erreur metier liee aux CV."""


class CvNotFoundError(CvError):
    """Le CV demande n'existe pas ou n'appartient pas a l'utilisateur."""


def list_cvs(db: Database, user_id: int) -> List[Cv]:
    """Liste les CV d'un utilisateur, du plus recemment modifie au plus ancien."""
    cursor = db.cvs.find({"user_id": user_id}).sort("updated_at", -1)
    return [Cv.from_document(document) for document in cursor]


def get_cv_owned(db: Database, cv_id: int, user_id: int) -> Cv:
    """Recupere un CV appartenant a l'utilisateur.

    Leve `CvNotFoundError` si le CV n'existe pas OU appartient a un autre
    utilisateur : on ne distingue jamais les deux cas cote client, afin de ne
    pas reveler l'existence de CV d'autrui (meme convention que l'auth).
    """
    document = db.cvs.find_one({"_id": cv_id, "user_id": user_id})
    if document is None:
        raise CvNotFoundError(cv_id)
    return Cv.from_document(document)


def get_cv_or_404(db: Database, cv_id: int, user_id: int) -> Cv:
    """Recupere un CV appartenant a l'utilisateur, sections incluses.

    Un document Mongo revient toujours complet en un seul aller-retour (pas
    d'equivalent au chargement paresseux SQLAlchemy) : cette fonction est
    equivalente a `get_cv_owned`, conservee sous ce nom pour ne pas changer
    la signature utilisee par les routes existantes.
    """
    return get_cv_owned(db, cv_id, user_id)


def create_cv(db: Database, user_id: int, payload: CvCreate) -> Cv:
    """Cree un CV vierge pour l'utilisateur."""
    now = datetime.now(timezone.utc)
    document = {
        "_id": next_id(db, "cvs"),
        "user_id": user_id,
        "name": payload.name,
        "status": "draft",
        "language": payload.language,
        "country_profile": "FR",
        "other_links": [],
        "visible_optional_fields": [],
        "design_settings": DesignSettings().model_dump(),
        "sections_order": list(DEFAULT_SECTIONS_ORDER),
        "hidden_sections": [],
        "template_id": DEFAULT_TEMPLATE_ID,
        "experiences": [],
        "education_entries": [],
        "skills": [],
        "languages": [],
        "certifications": [],
        "projects": [],
        "custom_sections": [],
        "created_at": now,
        "updated_at": now,
    }
    db.cvs.insert_one(document)
    return Cv.from_document(document)


def update_cv(db: Database, cv: Cv, payload: CvUpdate) -> Cv:
    """Applique une mise a jour partielle des champs plats du CV."""
    # `mode="json"` : serialise `birth_date` (type `date`) en ISO, seul format
    # que BSON accepte pour un champ date - voir cv_section_service.py.
    updates = payload.model_dump(mode="json", exclude_unset=True)
    updates["updated_at"] = datetime.now(timezone.utc)
    document = db.cvs.find_one_and_update(
        {"_id": cv.id},
        {"$set": updates},
        return_document=ReturnDocument.AFTER,
    )
    return Cv.from_document(document)


def touch(db: Database, cv: Cv) -> None:
    """Marque le CV comme modifie (par ex. apres remplacement d'une section enfant)."""
    db.cvs.update_one({"_id": cv.id}, {"$set": {"updated_at": datetime.now(timezone.utc)}})


def set_photo_url(db: Database, cv: Cv, photo_url: Optional[str]) -> Cv:
    """Met a jour la photo de profil (et `updated_at`, comme le declenchait l'`onupdate` SQL)."""
    document = db.cvs.find_one_and_update(
        {"_id": cv.id},
        {"$set": {"photo_url": photo_url, "updated_at": datetime.now(timezone.utc)}},
        return_document=ReturnDocument.AFTER,
    )
    return Cv.from_document(document)


def delete_cv(db: Database, cv: Cv) -> None:
    db.cvs.delete_one({"_id": cv.id})
    db.cv_versions.delete_many({"cv_id": cv.id})


def duplicate_cv(db: Database, cv: Cv, new_name: Optional[str] = None) -> Cv:
    """Duplique un CV et l'integralite de ses sections (copie profonde)."""
    source = db.cvs.find_one({"_id": cv.id})
    if source is None:
        raise CvNotFoundError(cv.id)

    clone = copy.deepcopy(source)
    now = datetime.now(timezone.utc)
    clone["_id"] = next_id(db, "cvs")
    clone["name"] = new_name or "{0} (copie)".format(source["name"])
    clone["created_at"] = now
    clone["updated_at"] = now

    db.cvs.insert_one(clone)
    return Cv.from_document(clone)


def compute_completeness(cv: Cv) -> int:
    """Calcule un score de completude (0-100) a partir des sections remplies."""
    score = 0
    if cv.first_name and cv.last_name and cv.email and cv.phone:
        score += COMPLETENESS_WEIGHTS["contact"]
    if cv.headline:
        score += COMPLETENESS_WEIGHTS["headline"]
    if cv.professional_summary and len(cv.professional_summary.strip()) >= 40:
        score += COMPLETENESS_WEIGHTS["summary"]
    if cv.experiences:
        score += COMPLETENESS_WEIGHTS["experiences"]
    if cv.education_entries:
        score += COMPLETENESS_WEIGHTS["education"]
    if len(cv.skills) >= 3:
        score += COMPLETENESS_WEIGHTS["skills"]
    if cv.languages:
        score += COMPLETENESS_WEIGHTS["languages"]
    return min(score, 100)


def to_read_model(cv: Cv) -> CvRead:
    """Serialise un CV en `CvRead`, en y injectant le score de completude calcule."""
    read = CvRead.model_validate(cv)
    read.completeness_score = compute_completeness(cv)
    return read


def to_list_item(cv: Cv) -> CvListItem:
    """Serialise un CV en `CvListItem` pour la liste du tableau de bord."""
    item = CvListItem.model_validate(cv)
    item.completeness_score = compute_completeness(cv)
    return item
