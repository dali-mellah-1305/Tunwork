"""Schemas du CV : document principal (informations personnelles, cible,
mise en forme) et ses sections repetables imbriquees en lecture.
"""

from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import HEX_COLOR_RE, validate_optional_url
from app.schemas.cv_custom_section import CvCustomSectionRead
from app.schemas.cv_sections import (
    CvCertificationRead,
    CvEducationRead,
    CvExperienceRead,
    CvLanguageRead,
    CvProjectRead,
    CvSkillRead,
)

CV_NAME_MAX_LENGTH = 150
SUMMARY_MAX_LENGTH = 2000
MAX_OTHER_LINKS = 10

CvStatus = Literal["draft", "completed"]
ExperienceLevel = Literal["etudiant", "junior", "confirme", "senior", "manager"]
CvSectionKey = Literal[
    "summary", "experiences", "education", "skills", "languages", "certifications", "projects", "custom"
]

DEFAULT_SECTIONS_ORDER: List[str] = [
    "summary",
    "experiences",
    "education",
    "skills",
    "languages",
    "certifications",
    "projects",
    "custom",
]


class OtherLink(BaseModel):
    """Un lien professionnel additionnel (site perso, reseau, ...)."""

    label: str = Field(..., min_length=1, max_length=60)
    url: str

    @model_validator(mode="after")
    def _validate_url(self) -> "OtherLink":
        validated = validate_optional_url(self.url)
        if validated is None:
            raise ValueError("URL invalide.")
        self.url = validated
        return self


class DesignSettings(BaseModel):
    """Parametres de mise en forme (variante IA + reglages manuels)."""

    visual_style: str = Field(default="default", max_length=40)
    primary_color: Optional[str] = None
    font: Optional[str] = Field(None, max_length=40)
    font_size: Optional[Literal["sm", "md", "lg"]] = None
    density: Optional[Literal["compact", "comfortable", "spacious"]] = None
    columns: int = Field(default=1, ge=1, le=2)

    @model_validator(mode="after")
    def _validate_color(self) -> "DesignSettings":
        if self.primary_color is not None and not HEX_COLOR_RE.match(self.primary_color):
            raise ValueError("La couleur doit etre au format hexadecimal (#rrggbb).")
        return self


class CvCreate(BaseModel):
    """Charge utile de creation d'un CV (les autres champs se remplissent ensuite)."""

    name: str = Field(default="Mon CV", max_length=CV_NAME_MAX_LENGTH)
    language: str = Field(default="fr", max_length=10)


class CvUpdate(BaseModel):
    """Mise a jour partielle des champs "plats" d'un CV (`PATCH /cv/{id}`).

    Seuls les champs explicitement fournis sont appliques (`exclude_unset`
    cote service) : un champ absent du payload reste inchange.
    """

    name: Optional[str] = Field(None, max_length=CV_NAME_MAX_LENGTH)
    status: Optional[CvStatus] = None
    language: Optional[str] = Field(None, max_length=10)

    first_name: Optional[str] = Field(None, max_length=80)
    last_name: Optional[str] = Field(None, max_length=80)
    headline: Optional[str] = Field(None, max_length=150)
    email: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=30)
    address: Optional[str] = Field(None, max_length=255)
    city: Optional[str] = Field(None, max_length=120)
    postal_code: Optional[str] = Field(None, max_length=20)
    country: Optional[str] = Field(None, max_length=120)
    birth_date: Optional[date] = None
    age: Optional[int] = Field(None, ge=0, le=120)
    driving_license: Optional[str] = Field(None, max_length=50)
    nationality: Optional[str] = Field(None, max_length=80)
    region: Optional[str] = Field(None, max_length=120)
    website_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    other_links: Optional[List[OtherLink]] = Field(None, max_length=MAX_OTHER_LINKS)
    visible_optional_fields: Optional[List[str]] = None

    professional_summary: Optional[str] = Field(None, max_length=SUMMARY_MAX_LENGTH)
    professional_objective: Optional[str] = Field(None, max_length=SUMMARY_MAX_LENGTH)
    years_experience: Optional[int] = Field(None, ge=0, le=80)

    target_job_title: Optional[str] = Field(None, max_length=150)
    target_job_description: Optional[str] = Field(None, max_length=5000)
    target_sector: Optional[str] = Field(None, max_length=120)
    target_experience_level: Optional[ExperienceLevel] = None

    design_settings: Optional[DesignSettings] = None
    sections_order: Optional[List[CvSectionKey]] = None
    hidden_sections: Optional[List[CvSectionKey]] = None

    @model_validator(mode="after")
    def _validate_urls(self) -> "CvUpdate":
        self.website_url = validate_optional_url(self.website_url)
        self.portfolio_url = validate_optional_url(self.portfolio_url)
        self.linkedin_url = validate_optional_url(self.linkedin_url)
        self.github_url = validate_optional_url(self.github_url)
        return self


class CvRead(BaseModel):
    """Representation complete d'un CV, sections repetables incluses."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    status: CvStatus
    language: str

    first_name: Optional[str] = None
    last_name: Optional[str] = None
    headline: Optional[str] = None
    photo_url: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    postal_code: Optional[str] = None
    country: Optional[str] = None
    birth_date: Optional[date] = None
    age: Optional[int] = None
    driving_license: Optional[str] = None
    nationality: Optional[str] = None
    region: Optional[str] = None
    website_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    other_links: List[OtherLink] = Field(default_factory=list)
    visible_optional_fields: List[str] = Field(default_factory=list)

    professional_summary: Optional[str] = None
    professional_objective: Optional[str] = None
    years_experience: Optional[int] = None

    target_job_title: Optional[str] = None
    target_job_description: Optional[str] = None
    target_sector: Optional[str] = None
    target_experience_level: Optional[ExperienceLevel] = None

    design_settings: DesignSettings = Field(default_factory=DesignSettings)
    sections_order: List[str] = Field(default_factory=lambda: list(DEFAULT_SECTIONS_ORDER))
    hidden_sections: List[str] = Field(default_factory=list)

    experiences: List[CvExperienceRead] = Field(default_factory=list)
    education_entries: List[CvEducationRead] = Field(default_factory=list)
    skills: List[CvSkillRead] = Field(default_factory=list)
    languages: List[CvLanguageRead] = Field(default_factory=list)
    certifications: List[CvCertificationRead] = Field(default_factory=list)
    projects: List[CvProjectRead] = Field(default_factory=list)
    custom_sections: List[CvCustomSectionRead] = Field(default_factory=list)

    completeness_score: int = 0
    created_at: datetime
    updated_at: datetime


class PhotoUploadResponse(BaseModel):
    """Reponse renvoyee apres l'upload reussi d'une photo de profil."""

    photo_url: str


class CvListItem(BaseModel):
    """Representation resumee d'un CV pour la liste du tableau de bord."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    status: CvStatus
    completeness_score: int = 0
    updated_at: datetime
