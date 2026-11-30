"""Schemas des routes /api/cover-letters : validation stricte des entrees et des sorties.

Les valeurs enumerees sont des listes fermees ; les textes libres sont bornes et
nettoyes (caracteres de controle retires) AVANT d'atteindre le moteur de prompts.
"""

import re
from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.ai_quota import QuotaRead
from app.schemas.common import validate_optional_url

LetterType = Literal["classic", "internship", "apprenticeship", "first_job", "career_change", "spontaneous"]
LetterTone = Literal["professional", "formal", "dynamic", "persuasive", "natural"]
LetterLanguage = Literal["fr", "en"]
LetterLength = Literal["short", "standard", "detailed"]
RefineAction = Literal["improve", "shorten", "expand", "change_tone"]
LetterExportFormat = Literal["pdf", "docx"]

SUBJECT_MAX = 200
SALUTATION_MAX = 200
CLOSING_MAX = 400
BODY_MAX = 8000
FREE_TEXT_MAX = 1000
JOB_CONTEXT_MAX = 4000
NAME_MAX = 200

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(value: Optional[str], *, multiline: bool = False) -> Optional[str]:
    """Retire les caracteres de controle, normalise les fins de ligne, supprime les bords."""
    if value is None:
        return None
    text = _CONTROL_CHARS.sub("", value.replace("\r\n", "\n").replace("\r", "\n"))
    if not multiline:
        text = " ".join(text.split())
    return text.strip()


def _optional_text(value: Optional[str], *, multiline: bool = False) -> Optional[str]:
    cleaned = clean_text(value, multiline=multiline)
    return cleaned or None


class CoverLetterGenerateRequest(BaseModel):
    cv_id: int
    # Offre de la base : le backend la recharge lui-meme (jamais de description fournie par le client).
    job_offer_id: Optional[int] = None
    # Offre issue des recommandations (corpus `job_db`, sans identifiant en base) : retrouvee par son URL.
    job_url: Optional[str] = Field(default=None, max_length=2000)
    # Candidature spontanee (sans offre en base) : intitule requis, entreprise et contexte facultatifs.
    job_title: Optional[str] = Field(default=None, max_length=NAME_MAX)
    company_name: Optional[str] = Field(default=None, max_length=NAME_MAX)
    job_context: Optional[str] = Field(default=None, max_length=JOB_CONTEXT_MAX)

    letter_type: LetterType = "classic"
    tone: LetterTone = "professional"
    language: LetterLanguage = "fr"
    length: LetterLength = "standard"
    motivation: Optional[str] = Field(default=None, max_length=FREE_TEXT_MAX)
    additional_instructions: Optional[str] = Field(default=None, max_length=FREE_TEXT_MAX)

    # Regeneration : remplace le contenu de cette lettre au lieu d'en creer une nouvelle.
    letter_id: Optional[int] = None

    @field_validator("job_title", "company_name")
    @classmethod
    def _clean_single_line(cls, value: Optional[str]) -> Optional[str]:
        return _optional_text(value)

    @field_validator("job_url")
    @classmethod
    def _check_url(cls, value: Optional[str]) -> Optional[str]:
        return validate_optional_url(value)

    @field_validator("job_context", "motivation", "additional_instructions")
    @classmethod
    def _clean_multiline(cls, value: Optional[str]) -> Optional[str]:
        return _optional_text(value, multiline=True)

    @model_validator(mode="after")
    def _require_target(self) -> "CoverLetterGenerateRequest":
        if self.job_offer_id is None and not self.job_url and not self.job_title:
            raise ValueError("Indiquez le poste visé ou choisissez une offre.")
        return self


class CoverLetterRefineRequest(BaseModel):
    action: RefineAction
    # Obligatoire pour `change_tone`.
    tone: Optional[LetterTone] = None
    # Texte COURANT de l'editeur (modifications manuelles comprises).
    body: str = Field(min_length=1, max_length=BODY_MAX)

    @field_validator("body")
    @classmethod
    def _clean_body(cls, value: str) -> str:
        cleaned = clean_text(value, multiline=True) or ""
        if not cleaned:
            raise ValueError("Le texte de la lettre est vide.")
        return cleaned

    @model_validator(mode="after")
    def _require_tone_for_change(self) -> "CoverLetterRefineRequest":
        if self.action == "change_tone" and self.tone is None:
            raise ValueError("Choisissez le ton à appliquer.")
        return self


class CoverLetterRefineResponse(BaseModel):
    body: str


class CoverLetterUpdate(BaseModel):
    subject: str = Field(min_length=1, max_length=SUBJECT_MAX)
    salutation: str = Field(min_length=1, max_length=SALUTATION_MAX)
    body: str = Field(min_length=1, max_length=BODY_MAX)
    closing: str = Field(min_length=1, max_length=CLOSING_MAX)

    @field_validator("subject", "salutation", "closing")
    @classmethod
    def _clean_line(cls, value: str) -> str:
        cleaned = clean_text(value) or ""
        if not cleaned:
            raise ValueError("Ce champ ne peut pas être vide.")
        return cleaned

    @field_validator("body")
    @classmethod
    def _clean_body(cls, value: str) -> str:
        cleaned = clean_text(value, multiline=True) or ""
        if not cleaned:
            raise ValueError("Le corps de la lettre ne peut pas être vide.")
        return cleaned


class CoverLetterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    cv_id: Optional[int] = None
    job_offer_id: Optional[int] = None
    job_title: str
    company_name: Optional[str] = None
    company_location: Optional[str] = None
    job_source_url: Optional[str] = None
    letter_type: LetterType
    tone: LetterTone
    language: LetterLanguage
    length: LetterLength
    motivation: Optional[str] = None
    additional_instructions: Optional[str] = None
    # Coordonnees du candidat figees a la generation (affichees dans l'apercu, ecrites dans les exports).
    sender: Dict[str, Optional[str]] = {}
    subject: str
    salutation: str
    body: str
    closing: str
    created_at: datetime
    updated_at: datetime


class CoverLetterListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_title: str
    company_name: Optional[str] = None
    letter_type: LetterType
    language: LetterLanguage
    created_at: datetime
    updated_at: datetime


class CoverLetterGenerateResponse(BaseModel):
    letter: CoverLetterRead
    quota: QuotaRead


class CoverLetterList(BaseModel):
    items: List[CoverLetterListItem]
