"""Schemas de l'historique de versions et des propositions de modification.

Le format de proposition est COMMUN aux trois actions qui modifient le CV
(Contenu, Forme, Erreurs eliminatoires) : un seul composant d'affichage cote
client, un seul validateur et un seul chemin de sauvegarde cote serveur.
"""

from datetime import datetime
from typing import Any, List, Literal, Optional, Union

from pydantic import BaseModel, Field

from app.models_mongo.cv_version import VERSION_SOURCES

VersionSource = Literal["generation", "design", "content", "form", "fixes", "job_fit", "manual"]

LABEL_MAX_LENGTH = 120
MAX_PROPOSALS = 200

# Une valeur de champ adressable : texte, liste de puces, ou objet (design).
ProposalValue = Union[str, List[str], dict, None]


class CvVersionRead(BaseModel):
    """Entree d'historique, sans son instantane (jamais renvoye en liste : trop volumineux)."""

    id: str
    parent_id: Optional[str] = None
    label: Optional[str] = None
    source: VersionSource = "manual"
    pinned: bool = False
    is_current: bool = False
    created_at: datetime


class CvHistoryRead(BaseModel):
    """Historique complet plus l'etat des commandes Annuler / Retablir."""

    versions: List[CvVersionRead] = Field(default_factory=list)
    current_version_id: Optional[str] = None
    can_undo: bool = False
    can_redo: bool = False


class CvVersionCreate(BaseModel):
    label: Optional[str] = Field(None, max_length=LABEL_MAX_LENGTH)
    source: VersionSource = "manual"


class CvVersionPin(BaseModel):
    pinned: bool


class ProposalWrite(BaseModel):
    """Une modification proposee, adressee par `target` (voir services/cv_targets.py)."""

    id: str = Field(..., min_length=1, max_length=64)
    target: str = Field(..., min_length=1, max_length=200)
    section_label: Optional[str] = Field(None, max_length=200)
    option_key: Optional[str] = Field(None, max_length=64)
    before: ProposalValue = None
    after: ProposalValue = None
    reason: Optional[str] = Field(None, max_length=500)
    auto_applicable: bool = False


class ProposalCheckRead(BaseModel):
    """Verdict du validateur anti-invention pour une proposition."""

    id: str
    target: str
    section_label: Optional[str] = None
    option_key: Optional[str] = None
    before: ProposalValue = None
    after: ProposalValue = None
    reason: Optional[str] = None
    auto_applicable: bool = False
    blocked: bool = False
    blocked_reasons: List[str] = Field(default_factory=list)


class ProposalValidateRequest(BaseModel):
    proposals: List[ProposalWrite] = Field(default_factory=list, max_length=MAX_PROPOSALS)


class ProposalValidateResponse(BaseModel):
    proposals: List[ProposalCheckRead] = Field(default_factory=list)


class ProposalApplyRequest(BaseModel):
    """`proposals` porte le lot complet, `proposal_ids` ceux que le candidat a retenus.

    Les propositions transitent par le client plutot que d'etre stockees entre
    la generation et l'application : elles sont ainsi revalidees contre l'etat
    reel du CV au moment ou elles sont appliquees, ce qui rattrape toute
    modification survenue entre-temps.
    """

    proposals: List[ProposalWrite] = Field(..., max_length=MAX_PROPOSALS)
    proposal_ids: List[str] = Field(..., min_length=1, max_length=MAX_PROPOSALS)
    source: VersionSource = "manual"
    label: Optional[str] = Field(None, max_length=LABEL_MAX_LENGTH)


class ProposalApplyResponse(BaseModel):
    applied: List[ProposalCheckRead] = Field(default_factory=list)
    rejected: List[ProposalCheckRead] = Field(default_factory=list)
    version_id: Optional[str] = None
    can_undo: bool = False
    can_redo: bool = False


class VersionDiffEntry(BaseModel):
    target: str
    section_label: Optional[str] = None
    before: ProposalValue = None
    after: ProposalValue = None


class VersionDiffResponse(BaseModel):
    changes: List[VersionDiffEntry] = Field(default_factory=list)


__all__ = [
    "VERSION_SOURCES",
    "CvHistoryRead",
    "CvVersionCreate",
    "CvVersionPin",
    "CvVersionRead",
    "ProposalApplyRequest",
    "ProposalApplyResponse",
    "ProposalCheckRead",
    "ProposalValidateRequest",
    "ProposalValidateResponse",
    "ProposalWrite",
    "VersionDiffEntry",
    "VersionDiffResponse",
]
