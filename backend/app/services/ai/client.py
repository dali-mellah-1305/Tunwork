"""Clients HTTP du fournisseur IA : Gemini, via son API compatible OpenAI."""

from functools import lru_cache
from typing import Tuple

from openai import DefaultHttpxClient, OpenAI

from app.core.config import settings


@lru_cache
def get_gemini_clients() -> Tuple[OpenAI, ...]:
    """Un client par cle du pool Gemini (ordre de `settings.gemini_api_keys`).

    Vide sans secret. Mis en cache (un client reutilise par cle) ; `settings` est
    lui-meme un singleton, donc ce cache reste coherent pour la duree du
    processus. Le client HTTP sous-jacent est partage : la cle part par requete,
    et chaque client HTTP coute un contexte TLS (7 cles : 1,5 s contre 0,2 s).
    """
    api_keys = settings.gemini_api_keys if settings.GEMINI_MODEL.strip() else []
    if not api_keys:
        return ()
    http_client = DefaultHttpxClient()
    return tuple(
        OpenAI(
            base_url=settings.GEMINI_BASE_URL,
            api_key=api_key,
            timeout=settings.GEMINI_TIMEOUT_SECONDS,
            max_retries=settings.GEMINI_MAX_RETRIES,
            http_client=http_client,
        )
        for api_key in api_keys
    )


def warm_up() -> None:
    """Cree les clients et charge le SDK au demarrage plutot que dans la premiere requete.

    `chat.completions` declenche les imports paresseux du SDK (~0,9 s mesurees) ;
    fait dans la route async, ce travail bloquerait la boucle d'evenements.
    """
    for client in get_gemini_clients():
        _ = client.chat.completions
