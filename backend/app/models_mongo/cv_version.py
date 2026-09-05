"""Modele de domaine pour les instantanes de CV (collection `cv_versions`).

Reste dans une collection separee (non imbriquee dans `cvs`) : la liste des
instantanes doit pouvoir grossir sans faire enfler le document CV principal.

Les versions sont IMMUABLES et CHAINEES : chaque action qui modifie le CV
insere une nouvelle version dont `parent_id` pointe vers celle qu'elle
remplace, puis deplace `cvs.current_version_id`. Aucune version deja ecrite
n'est jamais modifiee - c'est ce qui rend `Annuler` / `Retablir` fiables et
evite de rejouer le moindre appel IA (voir `services/cv_version_service.py`).
"""

from datetime import datetime
from typing import Any, Dict, Optional

from bson import ObjectId
from pydantic import BaseModel, ConfigDict

# Sources possibles d'une version, alignees sur les actions du produit.
VERSION_SOURCES = ("generation", "design", "content", "form", "fixes", "job_fit", "manual")


class CvVersion(BaseModel):
    model_config = ConfigDict(from_attributes=True, arbitrary_types_allowed=True)

    id: ObjectId
    cv_id: int
    parent_id: Optional[ObjectId] = None
    label: Optional[str] = None
    source: str = "manual"
    pinned: bool = False
    content_hash: Optional[str] = None
    snapshot: dict
    created_at: datetime

    @classmethod
    def from_document(cls, doc: Dict[str, Any]) -> "CvVersion":
        return cls(
            id=doc["_id"],
            cv_id=doc["cv_id"],
            parent_id=doc.get("parent_id"),
            label=doc.get("label"),
            source=doc.get("source", "manual"),
            pinned=doc.get("pinned", False),
            content_hash=doc.get("content_hash"),
            snapshot=doc["snapshot"],
            created_at=doc["created_at"],
        )
