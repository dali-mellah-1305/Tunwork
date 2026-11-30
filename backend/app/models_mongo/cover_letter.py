"""Modele de domaine lettre de motivation (collection `cover_letters`).

Un document = une lettre, dans sa DERNIERE version (pas d'historique). Il
conserve les parametres de generation (pour regenerer / retoucher), un instantane
des informations de l'offre et des coordonnees du candidat (la lettre reste
exportable meme si l'offre ou le CV change ensuite), et le contenu editable.

Jamais stocke : le prompt envoye au fournisseur IA, ni sa reponse brute.
"""

from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict


class CoverLetter(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    cv_id: Optional[int] = None

    # Offre visee : `job_offer_id` est vide pour une candidature spontanee saisie a la main.
    job_offer_id: Optional[int] = None
    job_title: str
    company_name: Optional[str] = None
    company_location: Optional[str] = None
    job_source_url: Optional[str] = None

    # Parametres de generation.
    letter_type: str
    tone: str
    language: str
    length: str
    motivation: Optional[str] = None
    additional_instructions: Optional[str] = None

    # Instantane des coordonnees du candidat au moment de la generation.
    sender: Dict[str, Optional[str]] = {}

    # Contenu editable.
    subject: str
    salutation: str
    body: str
    closing: str

    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_document(cls, document: Dict[str, Any]) -> "CoverLetter":
        flat = {key: value for key, value in document.items() if key != "_id"}
        return cls(id=document["_id"], **flat)

    def to_document(self) -> Dict[str, Any]:
        document = self.model_dump()
        document.pop("id")
        document["_id"] = self.id
        return document
