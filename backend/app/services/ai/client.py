"""Clients HTTP des fournisseurs IA compatibles OpenAI."""

from functools import lru_cache
from typing import Optional

from openai import OpenAI

from app.core.config import settings


@lru_cache
def get_baseten_client() -> Optional[OpenAI]:
    """Retourne le client GLM-5.3-Flash prioritaire, ou None sans secret.

    Baseten est compatible avec le SDK OpenAI deja utilise par le projet. Le
    SDK effectue un unique retry sur les erreurs transitoires avant que la
    couche de service ne decide, de facon centralisee, d'utiliser GLM-5.2.
    """
    if not settings.baseten_is_configured:
        return None
    return OpenAI(
        base_url=settings.BASETEN_BASE_URL,
        api_key=settings.BASETEN_API_KEY,
        timeout=settings.AI_TIMEOUT_SECONDS,
        max_retries=settings.BASETEN_MAX_RETRIES,
    )


@lru_cache
def get_client() -> Optional[OpenAI]:
    """Retourne un client configure vers NVIDIA Build, ou None si aucune cle IA n'est definie.

    Mis en cache (un seul client HTTP reutilise) ; `settings` est lui-meme un
    singleton, donc ce cache reste coherent pour la duree du processus.
    """
    if not settings.ai_is_configured:
        return None
    return OpenAI(
        base_url=settings.AI_BASE_URL,
        api_key=settings.AI_API_KEY,
        timeout=settings.AI_TIMEOUT_SECONDS,
        # Baseten a deja effectue le retry raisonnable du palier primaire. Le
        # secours GLM-5.2 ne recommence donc pas une seconde boucle de retries.
        max_retries=0,
    )


@lru_cache
def get_gemini_client() -> Optional[OpenAI]:
    """Retourne le client Gemini de dernier recours, ou None sans secret."""
    if not settings.gemini_is_configured:
        return None
    return OpenAI(
        base_url=settings.GEMINI_BASE_URL,
        api_key=settings.GEMINI_API_KEY,
        timeout=settings.GEMINI_TIMEOUT_SECONDS,
        max_retries=settings.GEMINI_MAX_RETRIES,
    )


@lru_cache
def get_openrouter_client() -> Optional[OpenAI]:
    """Client historique OpenRouter, non utilise par le routage LLM actif.

    Le conserver evite de casser un import interne existant pendant la
    transition, mais `_build_attempt_chain` n'ajoute volontairement plus ce
    provider a la chaine Baseten -> GLM-5.2 -> Gemini.
    """
    if not (settings.OPENROUTER_API_KEY.strip() and settings.OPENROUTER_MODEL.strip()):
        return None
    return OpenAI(
        base_url=settings.OPENROUTER_BASE_URL,
        api_key=settings.OPENROUTER_API_KEY,
        timeout=settings.AI_TIMEOUT_SECONDS,
        max_retries=0,  # voir get_client() ci-dessus
    )
