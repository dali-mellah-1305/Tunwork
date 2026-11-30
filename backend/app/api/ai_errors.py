"""Reponses d'erreur HTTP communes aux routes qui appellent le service IA.

503 (service IA indisponible) et 429 (quota de generations epuise) doivent
rester identiques d'une route a l'autre : le frontend s'appuie sur leur forme
(`detail.quota`, en-tete `Retry-After`). Voir 3_Essaies.md section G.
"""

from datetime import datetime, timezone

from fastapi import HTTPException, status

from app.schemas.ai_quota import QuotaRead
from app.services import ai_quota_service


def ai_unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Le service IA est momentanément indisponible.",
    )


def quota_exceeded(state: ai_quota_service.QuotaState) -> HTTPException:
    """429 : quota profil et/ou appareil epuise. Compose AVANT tout appel IA (3_Essaies.md section G)."""
    quota = QuotaRead.from_state(state)
    headers = None
    if quota.next_available_at is not None:
        # Heure locale du serveur : aucune notion de fuseau utilisateur n'existe
        # ailleurs dans ce projet (deploiement mono-fuseau) - voir 3_Essaies.md.
        local_time = quota.next_available_at.astimezone().strftime("%H:%M")
        message = (
            "Limite de génération atteinte. Votre prochaine génération sera "
            "disponible à partir de {0}.".format(local_time)
        )
        retry_after = max(1, int((quota.next_available_at - datetime.now(timezone.utc)).total_seconds()))
        headers = {"Retry-After": str(retry_after)}
    else:
        message = "Limite de génération atteinte. Réessayez dans quelques instants."
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail={"message": message, "reason": "RATE_LIMIT_REACHED", "quota": quota.model_dump(mode="json")},
        headers=headers,
    )
