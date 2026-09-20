"""Schemas des sections repetables d'un CV.

Chaque section expose un schema `*Write` (utilise par les endpoints de
remplacement en masse, `PUT /cv/{id}/<section>`) et un schema `*Read` qui y
ajoute `id`/`order_index`. Les tableaux et textes libres sont bornes pour
eviter les charges utiles disproportionnees.
"""

from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import validate_date_range, validate_optional_url

# Plafond absolu (pas la cible reelle : voir DESCRIPTION_CHAR_LIMIT cote
# frontend, frontend/utils/descriptionLimits.ts, ~200 caracteres pour tenir
# en 2 lignes visibles). 600 reste au-dessus de tout contenu deja enregistre
# aujourd'hui (mesure sur les CV existants : max reel 579 caracteres) - donc
# aucune donnee existante n'est invalidee - tout en empechant reellement un
# pave de texte disproportionne, contrairement a l'ancienne limite (3000).
DESCRIPTION_MAX_LENGTH = 600
LIST_ITEM_MAX_LENGTH = 300
MAX_LIST_ITEMS = 30
MAX_SECTION_ITEMS = 30

ContractType = Literal[
    "cdi", "cdd", "stage", "alternance", "freelance", "interim", "benevolat", "autre"
]
SkillCategory = Literal[
    # Valeurs historiques, conservees pour les CV deja crees.
    "technique",
    "metier",
    "management",
    "outils",
    "soft_skills",
    # Categories plus precises produites par le nouvel import.
    "langage",
    "framework",
    "bibliotheque",
    "base_de_donnees",
    "cloud",
    "devops",
    "outil",
    "methodologie",
    "systeme",
    "fonctionnel",
    "soft_skill",
    "autre",
]
SkillLevel = Literal["debutant", "intermediaire", "avance", "expert"]
LanguageScale = Literal["descriptive", "cecrl"]
DatePrecision = Literal["day", "month", "year"]
LanguageLevel = Literal[
    "debutant",
    "intermediaire",
    "professionnel",
    "courant",
    "bilingue",
    "maternelle",
    "A1",
    "A2",
    "B1",
    "B2",
    "C1",
    "C2",
]

BoundedStrList = List[str]


class CvExperienceWrite(BaseModel):
    """Une experience professionnelle."""

    job_title: str = Field(..., min_length=1, max_length=150)
    company: str = Field(..., min_length=1, max_length=150)
    city: Optional[str] = Field(None, max_length=120)
    country: Optional[str] = Field(None, max_length=120)
    contract_type: Optional[ContractType] = None
    start_date: Optional[date] = None
    start_date_precision: Optional[DatePrecision] = None
    end_date: Optional[date] = None
    end_date_precision: Optional[DatePrecision] = None
    is_current: bool = False
    description: Optional[str] = Field(None, max_length=DESCRIPTION_MAX_LENGTH)
    missions: Optional[List[str]] = Field(None, max_length=MAX_LIST_ITEMS)
    achievements: Optional[List[str]] = Field(None, max_length=MAX_LIST_ITEMS)
    technologies: Optional[List[str]] = Field(None, max_length=MAX_LIST_ITEMS)

    @model_validator(mode="after")
    def _validate_dates(self) -> "CvExperienceWrite":
        validate_date_range(self.start_date, self.end_date, self.is_current)
        return self


class CvExperienceRead(CvExperienceWrite):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int


class CvEducationWrite(BaseModel):
    """Une formation / un parcours academique."""

    degree: str = Field(..., min_length=1, max_length=150)
    institution: str = Field(..., min_length=1, max_length=150)
    field_of_study: Optional[str] = Field(None, max_length=150)
    city: Optional[str] = Field(None, max_length=120)
    country: Optional[str] = Field(None, max_length=120)
    start_date: Optional[date] = None
    start_date_precision: Optional[DatePrecision] = None
    end_date: Optional[date] = None
    end_date_precision: Optional[DatePrecision] = None
    is_current: bool = False
    description: Optional[str] = Field(None, max_length=DESCRIPTION_MAX_LENGTH)
    honors: Optional[str] = Field(None, max_length=150)
    projects: Optional[List[str]] = Field(None, max_length=MAX_LIST_ITEMS)

    @model_validator(mode="after")
    def _validate_dates(self) -> "CvEducationWrite":
        validate_date_range(self.start_date, self.end_date, self.is_current)
        return self


class CvEducationRead(CvEducationWrite):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int


class CvSkillWrite(BaseModel):
    """Une competence (technique, metier, management, outil, soft skill)."""

    name: str = Field(..., min_length=1, max_length=100)
    category: SkillCategory
    category_label: Optional[str] = Field(None, max_length=100)
    level: Optional[SkillLevel] = None
    years_experience: Optional[int] = Field(None, ge=0, le=60)


class CvSkillRead(CvSkillWrite):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int


class CvLanguageWrite(BaseModel):
    """Une langue parlee et son niveau."""

    name: str = Field(..., min_length=1, max_length=80)
    level_scale: LanguageScale = "descriptive"
    # L'absence de niveau doit rester une absence, pas devenir artificiellement
    # "intermediaire" lors d'un import.
    level: Optional[LanguageLevel] = None


class CvLanguageRead(CvLanguageWrite):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int


class CvCertificationWrite(BaseModel):
    """Une certification obtenue par le candidat."""

    name: str = Field(..., min_length=1, max_length=150)
    issuer: Optional[str] = Field(None, max_length=150)
    issue_date: Optional[date] = None
    issue_date_precision: Optional[DatePrecision] = None
    expiry_date: Optional[date] = None
    expiry_date_precision: Optional[DatePrecision] = None
    credential_id: Optional[str] = Field(None, max_length=120)
    url: Optional[str] = None

    @model_validator(mode="after")
    def _validate_url(self) -> "CvCertificationWrite":
        self.url = validate_optional_url(self.url)
        return self


class CvCertificationRead(CvCertificationWrite):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int


class CvProjectWrite(BaseModel):
    """Un projet (personnel, associatif, freelance, academique, ...)."""

    name: str = Field(..., min_length=1, max_length=150)
    role: Optional[str] = Field(None, max_length=150)
    description: Optional[str] = Field(None, max_length=DESCRIPTION_MAX_LENGTH)
    technologies: Optional[List[str]] = Field(None, max_length=MAX_LIST_ITEMS)
    url: Optional[str] = None
    repository_url: Optional[str] = None
    start_date: Optional[date] = None
    start_date_precision: Optional[DatePrecision] = None
    end_date: Optional[date] = None
    end_date_precision: Optional[DatePrecision] = None
    achievements: Optional[List[str]] = Field(None, max_length=MAX_LIST_ITEMS)

    @model_validator(mode="after")
    def _validate(self) -> "CvProjectWrite":
        self.url = validate_optional_url(self.url)
        self.repository_url = validate_optional_url(self.repository_url)
        validate_date_range(self.start_date, self.end_date)
        return self


class CvProjectRead(CvProjectWrite):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int
