"""Identification d'appareil pour le quota de generations IA (3_Essaies.md).

Ce n'est PAS une adresse MAC : dans une application web classique jointe via
un proxy Next.js, le serveur ne peut obtenir ni la MAC (donnee de couche 2,
jamais transmise au-dela du premier routeur) ni meme l'IP reelle du poste
client (voir 3_Essaies.md section B). L'identifiant retenu est un UUID pose
par le backend dans un cookie httpOnly, distinct du cookie d'authentification
(`app/api/deps.py`) : cette dependance ne porte que l'identification
d'appareil, jamais l'authentification.

L'UUID en clair ne sort jamais de cette fonction : seul son HMAC-SHA256 (donc
non reversible) est renvoye aux appelants et ecrit en base.
"""

import hashlib
import hmac
import uuid

from fastapi import Request, Response

from app.core.config import settings


def _hash_device_id(raw_device_id: str) -> str:
    """HMAC-SHA256 de l'identifiant d'appareil, jamais l'UUID en clair (3_Essaies.md section D)."""
    secret = settings.DEVICE_ID_HMAC_SECRET or settings.JWT_SECRET_KEY
    return hmac.new(secret.encode("utf-8"), raw_device_id.encode("utf-8"), hashlib.sha256).hexdigest()


def get_device_hash(request: Request, response: Response) -> str:
    """Lit le cookie appareil, en pose un nouveau si absent, retourne son HMAC.

    Depend de `Response` (et non uniquement de `Request`) car FastAPI permet
    d'ecrire des en-tetes sur la reponse finale depuis une dependance : c'est
    ce qui permet de poser le cookie sans dupliquer cette logique dans chaque
    route consommatrice.
    """
    raw_device_id = request.cookies.get(settings.DEVICE_COOKIE_NAME)
    if not raw_device_id:
        raw_device_id = str(uuid.uuid4())
        response.set_cookie(
            key=settings.DEVICE_COOKIE_NAME,
            value=raw_device_id,
            max_age=settings.DEVICE_COOKIE_MAX_AGE_SECONDS,
            httponly=True,
            secure=settings.AUTH_COOKIE_SECURE,
            samesite=settings.AUTH_COOKIE_SAMESITE,
            path="/",
        )
    return _hash_device_id(raw_device_id)
