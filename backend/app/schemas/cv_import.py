"""Contrat du brouillon d'import d'un CV.

Le brouillon reste ephemere : les preuves OCR sont presentees pour relecture,
puis seules les valeurs validees sont enregistrees via les endpoints CV.
Tous les ajouts sont optionnels afin de rester compatibles avec les anciens
clients et avec le mode degrade qui ne renvoie que ``raw_text``.
"""

from datetime import datetime
from typing import Annotated, Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.ai_quota import QuotaRead


DatePrecision = Literal["day", "month", "year"]
SkillName = Annotated[str, Field(min_length=1, max_length=100)]


class CvImportOtherLink(BaseModel):
    label: str = Field(default="Lien", min_length=1, max_length=60)
    url: str = Field(default="", max_length=500)


class CvImportPersonalInfo(BaseModel):
    first_name: Optional[str] = Field(None, max_length=80)
    last_name: Optional[str] = Field(None, max_length=80)
    full_name: Optional[str] = Field(None, max_length=161)
    headline: Optional[str] = Field(None, max_length=150)
    email: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=30)
    # Naissance: uniquement une vraie date complete ISO. Une valeur partielle
    # est rejetee plutot que completee artificiellement.
    birth_date: Optional[str] = Field(None, max_length=10)
    age: Optional[int] = Field(None, ge=0, le=120)
    address: Optional[str] = Field(None, max_length=255)
    postal_code: Optional[str] = Field(None, max_length=20)
    city: Optional[str] = Field(None, max_length=120)
    region: Optional[str] = Field(None, max_length=120)
    country: Optional[str] = Field(None, max_length=120)
    driving_license: Optional[str] = Field(None, max_length=50)
    nationality: Optional[str] = Field(None, max_length=80)
    website_url: Optional[str] = Field(None, max_length=500)
    portfolio_url: Optional[str] = Field(None, max_length=500)
    linkedin_url: Optional[str] = Field(None, max_length=500)
    github_url: Optional[str] = Field(None, max_length=500)
    other_links: List[CvImportOtherLink] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def _derive_full_name(self) -> "CvImportPersonalInfo":
        if not self.full_name:
            derived = " ".join(part.strip() for part in (self.first_name, self.last_name) if part and part.strip())
            self.full_name = derived or None
        return self


class CvImportExperience(BaseModel):
    job_title: str = Field(default="", max_length=150)
    company: str = Field(default="", max_length=150)
    city: Optional[str] = Field(None, max_length=120)
    country: Optional[str] = Field(None, max_length=120)
    contract_type: Optional[str] = Field(None, max_length=30)
    start_date: Optional[str] = None
    start_date_precision: Optional[DatePrecision] = None
    end_date: Optional[str] = None
    end_date_precision: Optional[DatePrecision] = None
    is_current: bool = False
    duration_months: Optional[int] = Field(None, ge=0, le=1440)
    description: Optional[str] = Field(None, max_length=3000)
    missions: List[str] = Field(default_factory=list, max_length=30)
    achievements: List[str] = Field(default_factory=list, max_length=30)
    technologies: List[str] = Field(default_factory=list, max_length=30)


class CvImportEducation(BaseModel):
    degree: str = Field(default="", max_length=150)
    institution: str = Field(default="", max_length=150)
    field_of_study: Optional[str] = Field(None, max_length=150)
    city: Optional[str] = Field(None, max_length=120)
    country: Optional[str] = Field(None, max_length=120)
    start_date: Optional[str] = None
    start_date_precision: Optional[DatePrecision] = None
    end_date: Optional[str] = None
    end_date_precision: Optional[DatePrecision] = None
    is_current: bool = False
    description: Optional[str] = Field(None, max_length=3000)
    honors: Optional[str] = Field(None, max_length=150)
    projects: List[str] = Field(default_factory=list, max_length=30)


class CvImportSkill(BaseModel):
    name: str = Field(default="", max_length=100)
    category: Optional[str] = Field(None, max_length=30)
    level: Optional[str] = Field(None, max_length=20)
    years_experience: Optional[int] = Field(None, ge=0, le=60)


class CvImportLanguage(BaseModel):
    name: str = Field(default="", max_length=80)
    level_scale: str = Field(default="descriptive", max_length=20)
    level: Optional[str] = Field(None, max_length=20)


class CvImportCertification(BaseModel):
    name: str = Field(default="", max_length=150)
    issuer: Optional[str] = Field(None, max_length=150)
    issue_date: Optional[str] = None
    issue_date_precision: Optional[DatePrecision] = None
    expiry_date: Optional[str] = None
    expiry_date_precision: Optional[DatePrecision] = None
    credential_id: Optional[str] = Field(None, max_length=120)
    url: Optional[str] = Field(None, max_length=500)


class CvImportProject(BaseModel):
    name: str = Field(default="", max_length=150)
    role: Optional[str] = Field(None, max_length=150)
    description: Optional[str] = Field(None, max_length=3000)
    technologies: List[str] = Field(default_factory=list, max_length=30)
    url: Optional[str] = Field(None, max_length=500)
    repository_url: Optional[str] = Field(None, max_length=500)
    start_date: Optional[str] = None
    start_date_precision: Optional[DatePrecision] = None
    end_date: Optional[str] = None
    end_date_precision: Optional[DatePrecision] = None
    achievements: List[str] = Field(default_factory=list, max_length=30)


class CvImportCustomSectionEntry(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    subtitle: Optional[str] = Field(None, max_length=200)
    organization: Optional[str] = Field(None, max_length=150)
    location: Optional[str] = Field(None, max_length=150)
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: Optional[str] = Field(None, max_length=3000)
    url: Optional[str] = Field(None, max_length=500)
    extra: Optional[Dict[str, str]] = None


class CvImportCustomSection(BaseModel):
    kind: str = Field(default="custom", max_length=40)
    title: str = Field(default="Autres informations", max_length=150)
    is_visible: bool = True
    entries: List[CvImportCustomSectionEntry] = Field(default_factory=list, max_length=50)


class CvImportFieldEvidence(BaseModel):
    """Provenance ephemere d'une valeur, indexee par son chemin JSON."""

    source_text: Optional[str] = None
    page: Optional[int] = Field(None, ge=1)
    bbox: Optional[List[float]] = Field(None, min_length=4, max_length=4)
    block_id: Optional[str] = None
    coordinate_space: Optional[str] = None
    # Confidence is absent when the model does not supply a calibrated score.
    layout_confidence: Optional[float] = Field(None, ge=0, le=1)
    interpretation_confidence: Optional[float] = Field(None, ge=0, le=1)
    # VL generation does not expose recognition confidence.
    ocr_confidence: Optional[float] = Field(None, ge=0, le=1)


class CvImportDraft(BaseModel):
    """Brouillon detecte a partir d'un fichier importe."""

    personal_info: CvImportPersonalInfo = Field(default_factory=CvImportPersonalInfo)
    professional_summary: Optional[str] = Field(None, max_length=2000)
    professional_objective: Optional[str] = Field(None, max_length=2000)
    target_job_title: Optional[str] = Field(None, max_length=150)
    target_job_description: Optional[str] = Field(None, max_length=5000)
    target_sector: Optional[str] = Field(None, max_length=120)
    target_experience_level: Optional[
        Literal["etudiant", "junior", "confirme", "senior", "manager"]
    ] = None
    years_experience: Optional[int] = Field(None, ge=0, le=80)
    experiences: List[CvImportExperience] = Field(default_factory=list, max_length=30)
    education: List[CvImportEducation] = Field(default_factory=list, max_length=30)
    # ``skills`` reste le contrat historique; ``skill_details`` porte les
    # metadonnees riches sans casser les anciens clients.
    skills: List[SkillName] = Field(default_factory=list, max_length=30)
    skill_details: List[CvImportSkill] = Field(default_factory=list, max_length=30)
    languages: List[CvImportLanguage] = Field(default_factory=list, max_length=30)
    certifications: List[CvImportCertification] = Field(default_factory=list, max_length=30)
    projects: List[CvImportProject] = Field(default_factory=list, max_length=30)
    custom_sections: List[CvImportCustomSection] = Field(default_factory=list, max_length=30)
    field_evidence: Dict[str, CvImportFieldEvidence] = Field(default_factory=dict)
    raw_text: str
    ai_structured: bool
    warnings: List[str] = Field(default_factory=list)
    quota: Optional[QuotaRead] = None
    # Photo d'identite trouvee dans le document (data URL JPEG, 512 px au plus).
    # Proposee au candidat : enregistree via POST /cv/{id}/photo s'il la garde.
    photo_data_url: Optional[str] = None


class CvImportJobError(BaseModel):
    """Erreur d'un job : meme statut et meme message que la route synchrone."""

    status_code: int
    message: str
    reason: Optional[str] = None
    quota: Optional[QuotaRead] = None


class CvImportJobRead(BaseModel):
    """Etat d'un job d'import (POST /cv/import/jobs puis GET /cv/import/jobs/{job_id})."""

    job_id: str
    status: Literal["queued", "running", "done", "error"]
    created_at: datetime
    deadline_at: datetime
    finished_at: Optional[datetime] = None
    result: Optional[CvImportDraft] = None
    error: Optional[CvImportJobError] = None
    # Durees par etape en ms (router, native_text, pdf_render, preprocess, ocr,
    # normalize, llm, mongo, total) : diagnostic, jamais de contenu.
    timings: Optional[Dict[str, int]] = None

    @classmethod
    def from_document(cls, job: Dict[str, Any]) -> "CvImportJobRead":
        return cls(job_id=job["_id"], **{key: value for key, value in job.items() if key in cls.model_fields})


# Type explicite pratique pour les consommateurs qui enrichissent les preuves
# avant validation Pydantic, sans imposer une forme aux metadonnees inconnues.
RawEvidenceMap = Dict[str, Dict[str, Any]]
