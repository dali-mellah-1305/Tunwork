"""Schemas des offres d'emploi (lecture publique, lecture/edition admin)."""

from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

JobOfferStatus = Literal["ACTIVE", "INACTIVE", "EXPIRED"]


class JobOfferPublic(BaseModel):
    """Vue candidat d'une offre : jamais `admin_locked_fields` (detail interne sans valeur candidat)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    company_name: Optional[str] = None
    description_html: Optional[str] = None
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
    status: JobOfferStatus


class JobOfferListItem(BaseModel):
    """Vue allegee pour les listes (candidat et admin) : pas de description complete."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    company_name: Optional[str] = None
    category: Optional[str] = None
    location: Optional[str] = None
    contract_type: Optional[str] = None
    publication_date: Optional[date] = None
    source: str
    status: JobOfferStatus


class PaginatedJobOffersPublic(BaseModel):
    items: List[JobOfferListItem]
    total: int
    page: int
    page_size: int


class JobOfferAdminRead(BaseModel):
    """Vue admin complete, y compris champs de gestion interne."""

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
    status: JobOfferStatus
    admin_locked_fields: List[str] = []
    last_seen_at: datetime
    scraped_at: datetime
    created_at: datetime
    updated_at: datetime


class PaginatedJobOffersAdmin(BaseModel):
    items: List[JobOfferAdminRead]
    total: int
    page: int
    page_size: int


class JobOfferUpdate(BaseModel):
    """Edition manuelle d'une offre : chaque champ fourni est ajoute a `admin_locked_fields`.

    Un scraping ulterieur ne l'ecrasera plus (voir plan_scraping.md section 7
    et `app/services/scraping/repository.py::upsert_offer`).
    """

    title: Optional[str] = Field(None, min_length=1, max_length=200)
    company_name: Optional[str] = Field(None, max_length=150)
    description_html: Optional[str] = None
    category: Optional[str] = Field(None, max_length=150)
    location: Optional[str] = Field(None, max_length=150)
    contract_type: Optional[str] = Field(None, max_length=80)
    experience_level: Optional[str] = Field(None, max_length=80)
    education_level: Optional[str] = Field(None, max_length=80)
    skills: Optional[List[str]] = None
    expiration_date: Optional[date] = None
    status: Optional[JobOfferStatus] = None
