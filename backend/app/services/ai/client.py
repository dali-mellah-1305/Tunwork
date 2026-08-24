"""Client HTTP vers le fournisseur IA (endpoint compatible OpenAI, ici NVIDIA)."""

from functools import lru_cache
from typing import Optional

from openai import OpenAI

from app.core.config import settings


@lru_cache
def get_client() -> Optional[OpenAI]:
    """Retourne un client configure, ou None si aucune cle IA n'est definie.

    Mis en cache (un seul client HTTP reutilise) ; `settings` est lui-meme un
    singleton, donc ce cache reste coherent pour la duree du processus.
    """
    if not settings.ai_is_configured:
        return None
    return OpenAI(
        base_url=settings.AI_BASE_URL,
        api_key=settings.AI_API_KEY,
        timeout=settings.AI_TIMEOUT_SECONDS,
    )
