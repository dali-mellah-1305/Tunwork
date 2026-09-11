"""Modele de domaine pour la consommation de tokens IA (collection `ai_usage`).

Un document = un appel fournisseur reellement execute et porteur d'un `usage`
exploitable (voir `app/services/ai/usage_context.py`). Jamais de tokens
estimes : uniquement ce que le fournisseur a effectivement renvoye.

`_id` en `ObjectId` genere par Mongo (comme `cv_versions`, pas via
`counters.next_id`) : aucune route ne reference un enregistrement par son id,
et cela evite un aller-retour supplementaire sur le chemin chaud d'une
generation. Voir tokens.md.
"""

from datetime import datetime
from typing import Any, Dict, Optional

from bson import ObjectId
from pydantic import BaseModel, ConfigDict

# Sort reserve a l'appel au moment de l'enregistrement : la reponse a pu etre
# exploitable, tronquee par la limite de tokens, ou vide. Dans les trois cas
# les tokens ont ete reellement factures (voir tokens.md §4).
USAGE_OUTCOMES = ("success", "truncated", "empty")


class AiUsage(BaseModel):
    model_config = ConfigDict(from_attributes=True, arbitrary_types_allowed=True)

    id: ObjectId
    user_id: int
    cv_id: Optional[int] = None
    feature: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    outcome: str
    latency_ms: int
    raw_usage: Optional[Dict[str, Any]] = None
    created_at: datetime

    @classmethod
    def from_document(cls, doc: Dict[str, Any]) -> "AiUsage":
        return cls(
            id=doc["_id"],
            user_id=doc["user_id"],
            cv_id=doc.get("cv_id"),
            feature=doc["feature"],
            provider=doc["provider"],
            model=doc["model"],
            input_tokens=doc["input_tokens"],
            output_tokens=doc["output_tokens"],
            total_tokens=doc["total_tokens"],
            outcome=doc["outcome"],
            latency_ms=doc["latency_ms"],
            raw_usage=doc.get("raw_usage"),
            created_at=doc["created_at"],
        )
