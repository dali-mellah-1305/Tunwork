"""Plafond de taille du corps de la requete d'import de CV, applique AVANT le multipart.

Starlette analyse l'integralite du multipart (et ecrit toute piece > 1 Mo dans
un fichier temporaire du serveur) avant meme que la route ne s'execute : le
controle par blocs de `cv_import._read_limited_upload` arrive donc trop tard
pour proteger le disque et la bande passante (voir OCR-05 dans ocr_audit.html).

Middleware ASGI pur (pas de `BaseHTTPMiddleware`, qui bufferise le corps) :
- `Content-Length` annonce au-dela de la limite -> 413 immediat, corps non lu ;
- corps sans `Content-Length` (chunked) ou mensonger -> les octets sont comptes
  au fil de la lecture et une `HTTPException(413)` est levee depuis `receive`
  (rendue au format `{message}` par le handler global de `main.py`).
"""

from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from app.core.config import settings

# Marge pour l'enveloppe multipart (boundaries, en-tetes de partie, autres champs).
_MULTIPART_OVERHEAD_BYTES = 64 * 1024


def _message() -> str:
    return "Le fichier dépasse la taille maximale autorisée ({0} Mo).".format(settings.MAX_IMPORT_FILE_SIZE_MB)


class ImportBodyLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or scope["path"] not in {
                "{0}/cv/import".format(settings.API_PREFIX),
                "{0}/cv/import/jobs".format(settings.API_PREFIX),
            }
        ):
            await self.app(scope, receive, send)
            return

        limit = settings.MAX_IMPORT_FILE_SIZE_MB * 1024 * 1024 + _MULTIPART_OVERHEAD_BYTES

        for name, value in scope["headers"]:
            if name == b"content-length":
                try:
                    declared = int(value)
                except ValueError:
                    declared = 0
                if declared > limit:
                    response = JSONResponse({"message": _message()}, status_code=413)
                    await response(scope, receive, send)
                    return
                break

        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise HTTPException(status_code=413, detail=_message())
            return message

        await self.app(scope, limited_receive, send)
