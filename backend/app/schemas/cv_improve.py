"""Schemas des quatre boutons d'amelioration : Design, Contenu, Forme, Audit."""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.ai import JOB_DESCRIPTION_MAX_LENGTH
from app.schemas.ai_quota import QuotaRead
from app.schemas.cv import CountryProfile, CvSectionKey, DesignSettings
from app.schemas.cv_version import ProposalCheckRead

FREE_NOTE_MAX_LENGTH = 200
MAX_OPTIONS = 40

ContentSection = Literal["headline", "summary", "experiences", "education", "projects", "custom"]
Severity = Literal["blocking", "important", "minor"]


# --- Design -----------------------------------------------------------------


class StyleUpdateRequest(BaseModel):
    """Mise a jour partielle de la mise en forme, plus l'ordre des sections.

    `sections_order` accompagne le style : le panneau Design le pilote via ses
    prereglages (profil junior / experimente / reconversion).

    `template_id`, quand fourni, est valide contre le registre (voir
    `services/cv_template_catalog.py`) puis son preset est fusionne dans
    `design_settings` cote serveur - un `design_settings` fourni dans la MEME
    requete est applique par-dessus ce preset (l'utilisateur affine, il ne
    l'ecrase pas silencieusement).
    """

    design_settings: Optional[DesignSettings] = None
    sections_order: Optional[List[CvSectionKey]] = None
    hidden_sections: Optional[List[CvSectionKey]] = None
    template_id: Optional[str] = Field(None, max_length=60)
    label: Optional[str] = Field(None, max_length=120)


class ContrastCheckResponse(BaseModel):
    color: str
    ratio: float
    passes: bool
    suggestion: Optional[str] = None


# --- Contenu et Forme -------------------------------------------------------


class ImproveContentRequest(BaseModel):
    sections: List[ContentSection] = Field(default_factory=list)
    # Sous-ensemble d'experiences a retravailler (par `order_index`).
    # `None` = toutes celles couvertes par `sections`.
    experience_indexes: Optional[List[int]] = None
    options: List[str] = Field(default_factory=list, max_length=MAX_OPTIONS)
    intensity: Optional[str] = None
    tone: Optional[str] = None
    length: Optional[str] = None
    target_role: Optional[str] = Field(None, max_length=150)
    job_description: Optional[str] = Field(None, max_length=JOB_DESCRIPTION_MAX_LENGTH)
    free_note: Optional[str] = Field(None, max_length=FREE_NOTE_MAX_LENGTH)


class ImproveFormRequest(BaseModel):
    # `register` cote client (cle du catalogue), `register_level` cote Python :
    # l'attribut `register` masquerait un attribut de `BaseModel`.
    model_config = ConfigDict(populate_by_name=True)

    sections: List[ContentSection] = Field(default_factory=list)
    experience_indexes: Optional[List[int]] = None
    options: List[str] = Field(default_factory=list, max_length=MAX_OPTIONS)
    bullet_length: Optional[str] = None
    vocabulary: Optional[str] = None
    register_level: Optional[str] = Field(None, alias="register")
    free_note: Optional[str] = Field(None, max_length=FREE_NOTE_MAX_LENGTH)


class MissingInfoRead(BaseModel):
    """Question posee par l'assistant quand une amelioration exige une donnee absente."""

    target: str = ""
    question: str


class ImproveResponse(BaseModel):
    """Propositions deja passees au validateur anti-invention.

    Les propositions bloquees sont conservees, avec leur motif : le candidat
    doit pouvoir constater ce qui a ete tente, pas seulement le resultat filtre.
    """

    proposals: List[ProposalCheckRead] = Field(default_factory=list)
    missing_info: List[MissingInfoRead] = Field(default_factory=list)
    deterministic_count: int = 0
    ai_available: bool = True
    # Absent quand aucun essai n'a ete reserve pour cette reponse (ex. IA non
    # configuree sans options deterministes -> 503 avant reservation).
    quota: Optional[QuotaRead] = None


# --- Audit ------------------------------------------------------------------


class AuditIssueRead(BaseModel):
    id: str
    category: str
    category_label: str
    severity: Severity
    title: str
    detail: str
    target: Optional[str] = None
    fix_mode: Literal["auto", "choice", "redirect", "none"] = "none"
    fix: Optional[Dict[str, Any]] = None


class SubScoreRead(BaseModel):
    """Un sous-score du diagnostic. `value=None` = non evaluable dans l'etat actuel (jamais invente)."""

    value: Optional[int] = None
    label: str
    unavailable_reason: Optional[str] = None


class AuditResponse(BaseModel):
    score: int
    country: CountryProfile
    country_label: str
    counts: Dict[str, int]
    issues: List[AuditIssueRead] = Field(default_factory=list)
    # Faux tant que la dependance de correction orthographique n'est pas
    # installee : le frontend l'annonce plutot que de laisser croire que les
    # fautes ont ete verifiees.
    spellcheck_available: bool = False
    # Fusion avec l'ancien score ATS (voir cv_scorecard_service) : sous-scores
    # a 8 axes, plus les signaux de correspondance avec une offre d'emploi
    # facultative.
    sub_scores: Dict[str, SubScoreRead] = Field(default_factory=dict)
    matched_keywords: List[str] = Field(default_factory=list)
    missing_keywords: List[str] = Field(default_factory=list)
    has_quantified_results: bool = False
    chronology_consistent: bool = True


class AuditFixRequest(BaseModel):
    issue_ids: List[str] = Field(..., min_length=1, max_length=100)
    country: Optional[CountryProfile] = None


class AuditFixResponse(BaseModel):
    proposals: List[ProposalCheckRead] = Field(default_factory=list)
