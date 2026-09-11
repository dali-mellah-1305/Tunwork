"""Schema du bloc `quota` ajoute aux reponses des endpoints IA compteurs (3_Essaies.md)."""

from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel

from app.services.ai_quota_service import QuotaState


class QuotaRead(BaseModel):
    limit: int
    remaining: int
    next_available_at: Optional[datetime] = None

    @classmethod
    def from_state(cls, state: QuotaState) -> "QuotaRead":
        """Convertit l'etat interne du service en reponse API.

        `next_available_at` est lu depuis Mongo : pymongo renvoie des
        datetimes naives (UTC implicite, meme convention que le reste du
        projet - voir `cv_versions.created_at`). On l'explicite en UTC avant
        serialisation pour que le JSON porte un offset explicite plutot
        qu'une date ambigue.
        """
        next_available_at = state.next_available_at
        if next_available_at is not None and next_available_at.tzinfo is None:
            next_available_at = next_available_at.replace(tzinfo=timezone.utc)
        return cls(limit=state.limit, remaining=state.remaining, next_available_at=next_available_at)
