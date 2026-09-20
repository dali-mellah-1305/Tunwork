"""Modele de domaine CV (collection `cvs`).

Les sections repetables (experiences, formations, competences, langues,
certifications, projets) et les sections personnalisees sont des documents
imbriques, pas des collections separees : elles n'ont pas de cycle de vie
independant du CV (elles sont toujours lues/ecrites avec lui, remplacees en
bloc a chaque sauvegarde - voir `services/cv_section_service.py`). Comme ces
elements n'ont plus d'identite de ligne en base, leur `id` expose par l'API
est reconstruit depuis leur position dans le tableau (`order_index + 1`) :
le frontend ne s'en sert jamais comme cle (il utilise un `client_id` genere
cote client), donc cela ne casse aucun contrat existant.

Chaque classe reprend les noms de champs de l'ancienne classe SQLAlchemy
correspondante (`app/models/cv*.py`) afin que les schemas Pydantic API
(`CvRead`, ...) et les services qui lisent un `Cv` par attribut
(`job_matching.py`, `ats_service.py`, `services/ai/service.py`) continuent
de fonctionner sans modification.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict

# Modele de mise en page par defaut (bibliotheque de gabarits, voir
# services/cv_template_catalog.py) : une seule colonne, photo affichee si
# presente - le rendu le plus proche du flux historique de CvDocument, pour
# qu'un CV cree avant cette fonctionnalite ne change pas visuellement tant
# que son proprietaire ne choisit pas explicitement un autre modele.
DEFAULT_TEMPLATE_ID = "europass_classic"


class CvExperience(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int
    job_title: str
    company: str
    city: Optional[str] = None
    country: Optional[str] = None
    contract_type: Optional[str] = None
    start_date: Optional[date] = None
    start_date_precision: Optional[str] = None
    end_date: Optional[date] = None
    end_date_precision: Optional[str] = None
    is_current: bool = False
    description: Optional[str] = None
    missions: Optional[List[str]] = None
    achievements: Optional[List[str]] = None
    technologies: Optional[List[str]] = None

    @classmethod
    def from_embedded(cls, data: Dict[str, Any]) -> "CvExperience":
        return cls(id=data["order_index"] + 1, **data)


class CvEducation(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int
    degree: str
    institution: str
    field_of_study: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    start_date: Optional[date] = None
    start_date_precision: Optional[str] = None
    end_date: Optional[date] = None
    end_date_precision: Optional[str] = None
    is_current: bool = False
    description: Optional[str] = None
    honors: Optional[str] = None
    projects: Optional[List[str]] = None

    @classmethod
    def from_embedded(cls, data: Dict[str, Any]) -> "CvEducation":
        return cls(id=data["order_index"] + 1, **data)


class CvSkill(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int
    name: str
    category: str
    category_label: Optional[str] = None
    level: Optional[str] = None
    years_experience: Optional[int] = None

    @classmethod
    def from_embedded(cls, data: Dict[str, Any]) -> "CvSkill":
        return cls(id=data["order_index"] + 1, **data)


class CvLanguage(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int
    name: str
    level_scale: str = "descriptive"
    level: Optional[str] = None

    @classmethod
    def from_embedded(cls, data: Dict[str, Any]) -> "CvLanguage":
        return cls(id=data["order_index"] + 1, **data)


class CvCertification(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int
    name: str
    issuer: Optional[str] = None
    issue_date: Optional[date] = None
    issue_date_precision: Optional[str] = None
    expiry_date: Optional[date] = None
    expiry_date_precision: Optional[str] = None
    credential_id: Optional[str] = None
    url: Optional[str] = None

    @classmethod
    def from_embedded(cls, data: Dict[str, Any]) -> "CvCertification":
        return cls(id=data["order_index"] + 1, **data)


class CvProject(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int
    name: str
    role: Optional[str] = None
    description: Optional[str] = None
    technologies: Optional[List[str]] = None
    url: Optional[str] = None
    repository_url: Optional[str] = None
    start_date: Optional[date] = None
    start_date_precision: Optional[str] = None
    end_date: Optional[date] = None
    end_date_precision: Optional[str] = None
    achievements: Optional[List[str]] = None

    @classmethod
    def from_embedded(cls, data: Dict[str, Any]) -> "CvProject":
        return cls(id=data["order_index"] + 1, **data)


class CvCustomSectionEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int
    title: Optional[str] = None
    subtitle: Optional[str] = None
    organization: Optional[str] = None
    location: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    description: Optional[str] = None
    url: Optional[str] = None
    extra: Optional[Dict[str, str]] = None

    @classmethod
    def from_embedded(cls, data: Dict[str, Any]) -> "CvCustomSectionEntry":
        return cls(id=data["order_index"] + 1, **data)


class CvCustomSection(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int
    kind: str
    title: str
    is_visible: bool = True
    entries: List[CvCustomSectionEntry] = []

    @classmethod
    def from_embedded(cls, data: Dict[str, Any]) -> "CvCustomSection":
        entries = [CvCustomSectionEntry.from_embedded(entry) for entry in data.get("entries", [])]
        flat = {key: value for key, value in data.items() if key != "entries"}
        return cls(id=flat["order_index"] + 1, entries=entries, **flat)


class Cv(BaseModel):
    """CV d'un candidat : informations personnelles, cible, mise en forme et sections."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    status: str = "draft"
    language: str = "fr"
    # Pays de candidature : pilote les regles d'audit dependantes du contexte
    # (photo, age, situation familiale). Defaut "FR" pour les CV anterieurs.
    country_profile: str = "FR"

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
    other_links: Optional[list] = None
    visible_optional_fields: Optional[list] = None

    professional_summary: Optional[str] = None
    professional_objective: Optional[str] = None
    years_experience: Optional[int] = None

    target_job_title: Optional[str] = None
    target_job_description: Optional[str] = None
    target_sector: Optional[str] = None
    target_experience_level: Optional[str] = None

    design_settings: Optional[dict] = None
    sections_order: Optional[list] = None
    hidden_sections: Optional[list] = None
    # Modele choisi dans la bibliotheque de gabarits (cf. DEFAULT_TEMPLATE_ID
    # ci-dessus). Seul services/cv_template_catalog.py interprete cet id.
    template_id: str = DEFAULT_TEMPLATE_ID

    experiences: List[CvExperience] = []
    education_entries: List[CvEducation] = []
    skills: List[CvSkill] = []
    languages: List[CvLanguage] = []
    certifications: List[CvCertification] = []
    projects: List[CvProject] = []
    custom_sections: List[CvCustomSection] = []

    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_document(cls, doc: Dict[str, Any]) -> "Cv":
        flat = {
            key: value
            for key, value in doc.items()
            if key
            not in (
                "_id",
                "experiences",
                "education_entries",
                "skills",
                "languages",
                "certifications",
                "projects",
                "custom_sections",
            )
        }
        # CV cree avant l'introduction de la bibliotheque de modeles : aucune
        # ecriture en base necessaire, le champ recoit son defaut a la lecture
        # (meme logique que le repli applique par cv_template_catalog.get_template).
        flat.setdefault("template_id", DEFAULT_TEMPLATE_ID)
        return cls(
            id=doc["_id"],
            experiences=[CvExperience.from_embedded(item) for item in doc.get("experiences", [])],
            education_entries=[CvEducation.from_embedded(item) for item in doc.get("education_entries", [])],
            skills=[CvSkill.from_embedded(item) for item in doc.get("skills", [])],
            languages=[CvLanguage.from_embedded(item) for item in doc.get("languages", [])],
            certifications=[CvCertification.from_embedded(item) for item in doc.get("certifications", [])],
            projects=[CvProject.from_embedded(item) for item in doc.get("projects", [])],
            custom_sections=[CvCustomSection.from_embedded(item) for item in doc.get("custom_sections", [])],
            **flat,
        )
