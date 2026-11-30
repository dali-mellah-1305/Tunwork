"""Persistance et regles d'acces des lettres de motivation (collection `cover_letters`).

Fonctions prenant `db` en premier argument (convention de `cv_service`). Toute
lecture/ecriture est filtree par `user_id` : une lettre d'un autre utilisateur est
indiscernable d'une lettre inexistante (`CoverLetterNotFoundError` -> 404).
"""

from datetime import datetime, timezone
from typing import Dict, List, Optional

from pymongo.database import Database

from app.core.config import settings
from app.models_mongo.counters import next_id
from app.models_mongo.cover_letter import CoverLetter
from app.schemas.cover_letter import CoverLetterGenerateRequest, CoverLetterUpdate
from app.services import job_matching, job_offer_service
from app.services.ai.cover_letter_ai import LetterContent
from app.services.cover_letter_context import JobTarget, target_from_offer, target_from_params, target_from_record

COLLECTION = "cover_letters"


class CoverLetterError(Exception):
    """Erreur metier liee aux lettres de motivation."""


class CoverLetterNotFoundError(CoverLetterError):
    """La lettre n'existe pas ou n'appartient pas a l'utilisateur."""


class JobTargetNotFoundError(CoverLetterError):
    """L'offre visee n'existe pas (ou n'est plus utilisable) et aucun poste n'a ete saisi."""


class CoverLetterLimitError(CoverLetterError):
    """Plafond de lettres enregistrees atteint."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def params_from_letter(letter: CoverLetter) -> CoverLetterGenerateRequest:
    """Parametres de generation d'une lettre existante (retouches : meme contexte que la generation)."""
    return CoverLetterGenerateRequest(
        cv_id=letter.cv_id or 0,
        job_offer_id=letter.job_offer_id,
        job_url=letter.job_source_url,
        job_title=letter.job_title,
        company_name=letter.company_name,
        letter_type=letter.letter_type,
        tone=letter.tone,
        language=letter.language,
        length=letter.length,
        motivation=letter.motivation,
        additional_instructions=letter.additional_instructions,
    )


def get_letter_or_404(db: Database, letter_id: int, user_id: int) -> CoverLetter:
    document = db[COLLECTION].find_one({"_id": letter_id, "user_id": user_id})
    if document is None:
        raise CoverLetterNotFoundError(letter_id)
    return CoverLetter.from_document(document)


def list_letters(db: Database, user_id: int) -> List[CoverLetter]:
    cursor = db[COLLECTION].find({"user_id": user_id}).sort("updated_at", -1)
    return [CoverLetter.from_document(document) for document in cursor]


def ensure_can_create(db: Database, user_id: int) -> None:
    """Leve `CoverLetterLimitError` si le candidat a atteint son plafond (0 = illimite)."""
    limit = settings.COVER_LETTER_MAX_PER_USER
    if limit > 0 and db[COLLECTION].count_documents({"user_id": user_id}) >= limit:
        raise CoverLetterLimitError(limit)


def resolve_target(db: Database, params: CoverLetterGenerateRequest) -> JobTarget:
    """Poste vise, charge cote SERVEUR : jamais de description d'offre fournie par le client pour une offre connue.

    Ordre : offre en base (`job_offer_id`) -> offre du corpus de recommandations (`job_url`) -> saisie du
    candidat (candidature spontanee, ou offre du corpus qui n'existe plus mais dont il connait l'intitule).
    Une offre en base introuvable ou masquee n'est jamais remplacee par la saisie : 404.
    """
    if params.job_offer_id is not None:
        try:
            return target_from_offer(job_offer_service.get_offer_for_application(db, params.job_offer_id))
        except job_offer_service.JobOfferNotFoundError:
            raise JobTargetNotFoundError(params.job_offer_id)
    if params.job_url:
        record = job_matching.find_job_record(params.job_url)
        if record is not None:
            return target_from_record(record)
    if params.job_title:
        return target_from_params(params)
    raise JobTargetNotFoundError(params.job_url)


def _generation_fields(
    params: CoverLetterGenerateRequest, target: JobTarget, sender: Dict[str, Optional[str]], content: LetterContent
) -> Dict[str, object]:
    return {
        "job_offer_id": target.offer_id,
        "job_title": target.title,
        "company_name": target.company_name,
        "company_location": target.location,
        "job_source_url": target.source_url,
        "cv_id": params.cv_id,
        "letter_type": params.letter_type,
        "tone": params.tone,
        "language": params.language,
        "length": params.length,
        "motivation": params.motivation,
        "additional_instructions": params.additional_instructions,
        "sender": sender,
        "subject": content.subject,
        "salutation": content.salutation,
        "body": content.body,
        "closing": content.closing,
    }


def create_letter(
    db: Database,
    user_id: int,
    params: CoverLetterGenerateRequest,
    target: JobTarget,
    sender: Dict[str, Optional[str]],
    content: LetterContent,
) -> CoverLetter:
    now = _utcnow()
    document = {
        "_id": next_id(db, COLLECTION),
        "user_id": user_id,
        **_generation_fields(params, target, sender, content),
        "created_at": now,
        "updated_at": now,
    }
    db[COLLECTION].insert_one(document)
    return CoverLetter.from_document(document)


def replace_generated(
    db: Database,
    letter: CoverLetter,
    params: CoverLetterGenerateRequest,
    target: JobTarget,
    sender: Dict[str, Optional[str]],
    content: LetterContent,
) -> CoverLetter:
    """Regeneration : remplace le contenu ET les parametres de la lettre existante."""
    fields = {**_generation_fields(params, target, sender, content), "updated_at": _utcnow()}
    db[COLLECTION].update_one({"_id": letter.id, "user_id": letter.user_id}, {"$set": fields})
    return get_letter_or_404(db, letter.id, letter.user_id)


def update_content(db: Database, letter: CoverLetter, payload: CoverLetterUpdate) -> CoverLetter:
    fields = {**payload.model_dump(), "updated_at": _utcnow()}
    db[COLLECTION].update_one({"_id": letter.id, "user_id": letter.user_id}, {"$set": fields})
    return get_letter_or_404(db, letter.id, letter.user_id)


def delete_letter(db: Database, letter: CoverLetter) -> None:
    db[COLLECTION].delete_one({"_id": letter.id, "user_id": letter.user_id})
