"""Schemas des sections personnalisees (benevolat, publications, interets, ...)."""

from datetime import date
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import validate_date_range, validate_optional_url

DESCRIPTION_MAX_LENGTH = 3000
MAX_ENTRIES_PER_SECTION = 50

CustomSectionKind = Literal[
    "benevolat",
    "associations",
    "publications",
    "conferences",
    "prix",
    "interets",
    "references",
    "formations_complementaires",
    "activites",
    "custom",
]


class CvCustomSectionEntryWrite(BaseModel):
    """Un element d'une section personnalisee.

    Le sens des champs depend du `kind` de la section parente : pour
    "interets", seul `title` est utilise (rendu en tag) ; pour "references",
    `extra` porte les coordonnees de contact.
    """

    title: Optional[str] = Field(None, max_length=200)
    subtitle: Optional[str] = Field(None, max_length=200)
    organization: Optional[str] = Field(None, max_length=150)
    location: Optional[str] = Field(None, max_length=150)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    description: Optional[str] = Field(None, max_length=DESCRIPTION_MAX_LENGTH)
    url: Optional[str] = None
    extra: Optional[Dict[str, str]] = None

    @model_validator(mode="after")
    def _validate(self) -> "CvCustomSectionEntryWrite":
        self.url = validate_optional_url(self.url)
        validate_date_range(self.start_date, self.end_date)
        return self


class CvCustomSectionEntryRead(CvCustomSectionEntryWrite):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int


class CvCustomSectionWrite(BaseModel):
    """Une section personnalisee et ses elements."""

    kind: CustomSectionKind
    title: str = Field(..., min_length=1, max_length=150)
    is_visible: bool = True
    entries: List[CvCustomSectionEntryWrite] = Field(default_factory=list, max_length=MAX_ENTRIES_PER_SECTION)


class CvCustomSectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_index: int
    kind: CustomSectionKind
    title: str
    is_visible: bool
    entries: List[CvCustomSectionEntryRead]
