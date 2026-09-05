"""Schemas du CV : document principal (informations personnelles, cible,
mise en forme) et ses sections repetables imbriquees en lecture.
"""

from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models_mongo.cv import DEFAULT_TEMPLATE_ID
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
# Pays de candidature : pilote les regles d'audit dependantes du contexte
# (photo, age, situation familiale, format de date) - voir cv_audit_service.
CountryProfile = Literal["FR", "DE", "TN", "UK", "US", "CA", "INT"]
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
    """Parametres de mise en forme (choix de modele + variante IA + reglages manuels).

    Le CV choisit un modele dans la bibliotheque de gabarits (`Cv.template_id`,
    voir `services/cv_template_catalog.py`), qui applique un PRESET de ces
    reglages ; ceux-ci restent ensuite ajustables un a un via le panneau
    Design, sans jamais etre verrouilles par le modele choisi. Le modele pose
    donc une base coherente, ces champs demeurent les leviers de mise en forme
    fins - le panneau Design du frontend et l'axe "design" du service IA
    n'ecrivent rien d'autre.

    Tous les champs ajoutes sont optionnels et valent `None` par defaut, afin
    que les CV crees avant leur introduction restent valides et rendus
    exactement comme avant.
    """

    visual_style: str = Field(default="default", max_length=40)

    # Couleurs : `primary_color` existe de longue date (titres, filets),
    # `accent_color` et `text_color` completent la palette choisie.
    palette_key: Optional[str] = Field(None, max_length=40)
    primary_color: Optional[str] = None
    accent_color: Optional[str] = None
    text_color: Optional[str] = None

    # Typographie : `font` reste la police du corps (compatibilite),
    # `heading_font` celle des titres.
    font_pair_key: Optional[str] = Field(None, max_length=40)
    font: Optional[str] = Field(None, max_length=40)
    heading_font: Optional[str] = Field(None, max_length=40)

    # Densite : `font_size`/`density` (existants, discrets) coexistent avec les
    # reglages fins du panneau Design.
    font_size: Optional[Literal["sm", "md", "lg"]] = None
    density: Optional[Literal["compact", "comfortable", "spacious"]] = None
    body_size_pt: Optional[float] = Field(None, ge=9, le=12)
    line_height: Optional[Literal["compact", "balanced", "airy"]] = None
    margins: Optional[Literal["narrow", "normal", "wide"]] = None
    section_gap_px: Optional[int] = Field(None, ge=4, le=20)
    target_length: Optional[Literal["one_page", "two_pages", "auto"]] = None

    # Mise en page. `columns` est conserve (utilise par l'existant) et reste
    # coherent avec `layout` : voir `_sync_columns`.
    layout: Optional[Literal["single", "two_column", "sidebar", "header_band"]] = None
    columns: int = Field(default=1, ge=1, le=2)

    # Elements visuels (interrupteurs du panneau Design).
    show_photo: Optional[bool] = None
    show_contact_icons: Optional[bool] = None
    show_skill_bars: Optional[bool] = None
    show_section_dividers: Optional[bool] = None
    show_timeline: Optional[bool] = None
    show_page_numbers: Optional[bool] = None
    show_watermark: Optional[bool] = None

    @model_validator(mode="after")
    def _validate_colors(self) -> "DesignSettings":
        for field in ("primary_color", "accent_color", "text_color"):
            value = getattr(self, field)
            if value is not None and not HEX_COLOR_RE.match(value):
                raise ValueError("Les couleurs doivent etre au format hexadecimal (#rrggbb).")
        return self

    @model_validator(mode="after")
    def _sync_columns(self) -> "DesignSettings":
        # `columns` precede `layout` dans le modele : les garder alignes evite
        # qu'un ancien lecteur de `columns` et le nouveau rendu ne se
        # contredisent sur la meme mise en page.
        if self.layout is not None:
            self.columns = 2 if self.layout in ("two_column", "sidebar") else 1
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
    country_profile: Optional[CountryProfile] = None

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
    template_id: Optional[str] = Field(None, max_length=60)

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
    country_profile: CountryProfile = "FR"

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
    template_id: str = DEFAULT_TEMPLATE_ID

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
