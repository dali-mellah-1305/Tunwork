"""Modele de domaine offre d'emploi (collection `job_offers`).

Une offre peut provenir de plusieurs sources (`source = "tunijobs"`,
`"tunisietravail"`, `"keejob"`, ...) : voir `app/services/scraping/sources/`. La deduplication
inter-scraping repose sur `dedup_key` (calcule par
`app/services/scraping/dedup.py`), unique par source (index compose
`(source, dedup_key)` dans `app/database/mongo.py`).

`admin_locked_fields` retient les noms de champs modifies manuellement par un
administrateur : un scraping ulterieur ne doit jamais les ecraser (voir
`app/services/scraping/repository.py::upsert_offer`).
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict

ACTIVE_STATUS = "ACTIVE"
INACTIVE_STATUS = "INACTIVE"
EXPIRED_STATUS = "EXPIRED"


class JobOffer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    company_name: Optional[str] = None
    description_html: Optional[str] = None
    description_text: Optional[str] = None
    category: Optional[str] = None
    location: Optional[str] = None
    contract_type: Optional[str] = None
    experience_level: Optional[str] = None
    education_level: Optional[str] = None
    skills: List[str] = []

    publication_date: Optional[date] = None
    expiration_date: Optional[date] = None

    source: str
    source_url: str
    source_reference: Optional[str] = None
    external_id: Optional[str] = None
    dedup_key: str

    status: str = ACTIVE_STATUS
    admin_locked_fields: List[str] = []

    last_seen_at: datetime
    scraped_at: datetime
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_document(cls, document: Dict[str, Any]) -> "JobOffer":
        flat = {key: value for key, value in document.items() if key != "_id"}
        return cls(id=document["_id"], **flat)

    def to_document(self) -> Dict[str, Any]:
        # `publication_date`/`expiration_date` (type `date`) sont serialisees en
        # ISO, seul format que BSON accepte pour une date sans heure (meme
        # convention que `birth_date` dans `app/models_mongo/cv.py`) ; les champs
        # `datetime` restent des objets natifs (BSON Date), comme sur `User`/`Cv`.
        return {
            "_id": self.id,
            "title": self.title,
            "company_name": self.company_name,
            "description_html": self.description_html,
            "description_text": self.description_text,
            "category": self.category,
            "location": self.location,
            "contract_type": self.contract_type,
            "experience_level": self.experience_level,
            "education_level": self.education_level,
            "skills": self.skills,
            "publication_date": self.publication_date.isoformat() if self.publication_date else None,
            "expiration_date": self.expiration_date.isoformat() if self.expiration_date else None,
            "source": self.source,
            "source_url": self.source_url,
            "source_reference": self.source_reference,
            "external_id": self.external_id,
            "dedup_key": self.dedup_key,
            "status": self.status,
            "admin_locked_fields": self.admin_locked_fields,
            "last_seen_at": self.last_seen_at,
            "scraped_at": self.scraped_at,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
