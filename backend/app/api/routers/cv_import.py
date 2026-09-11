"""Route d'import d'un ancien CV (PDF/DOCX/PNG/JPG/JPEG)."""

from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pymongo.database import Database
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_current_user
from app.api.device import get_device_hash
from app.core.config import settings
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.ai_quota import QuotaRead
from app.schemas.cv_import import CvImportDraft
from app.services import ai_quota_service, cv_import_service
from app.services.ai import service as ai_service
from app.services.ai import usage_context

router = APIRouter(prefix="/cv", tags=["cv-import"])

_READ_CHUNK_SIZE = 1024 * 1024  # 1 Mo


def _quota_exceeded(state: ai_quota_service.QuotaState) -> HTTPException:
    """429 : quota profil et/ou appareil epuise. Compose AVANT tout appel IA (3_Essaies.md section G)."""
    quota = QuotaRead.from_state(state)
    headers = None
    if quota.next_available_at is not None:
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


async def _read_limited_upload(file: UploadFile, max_bytes: int) -> bytes:
    """Lit un upload par morceaux pour ne jamais charger un fichier geant en RAM.

    `await file.read()` sans limite ecrirait puis chargerait l'integralite du
    corps (ex. 1 Go) avant le controle de taille -> OOM. Ici on s'arrete des
    que `max_bytes` est depasse et on laisse `extract_document()` lever le
    `413` via `FileTooLargeError`.
    """
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(_READ_CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise cv_import_service.FileTooLargeError(total)
        chunks.append(chunk)
    return b"".join(chunks)


@router.post(
    "/import",
    response_model=CvImportDraft,
    summary="Importer un ancien CV (PDF, PNG, JPG, JPEG ou DOCX)",
)
async def import_cv(
    file: UploadFile = File(...),
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
    device_hash: str = Depends(get_device_hash),
) -> CvImportDraft:
    max_bytes = settings.MAX_IMPORT_FILE_SIZE_MB * 1024 * 1024
    try:
        content = await _read_limited_upload(file, max_bytes)
    except cv_import_service.FileTooLargeError:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Le fichier dépasse la taille maximale autorisée ({0} Mo).".format(
                settings.MAX_IMPORT_FILE_SIZE_MB
            ),
        )

    # extract_document() et build_draft() sont synchrones et potentiellement
    # longues (OCR CPU-bound, appel HTTP au service IA) : executees telles
    # quelles dans une route async, elles bloqueraient la boucle d'evenements
    # uvicorn en entier pendant toute leur duree (plus aucune autre requete,
    # meme /api/health, ne serait servie entre-temps). run_in_threadpool les
    # delegue a un thread pour que le serveur reste reactif pendant l'import.
    try:
        extracted = await run_in_threadpool(cv_import_service.extract_document, file, content)
    except cv_import_service.LegacyDocFormatError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Le format .doc (Word 97-2003) n'est pas pris en charge. "
                "Enregistrez votre document au format .docx ou PDF dans Word "
                "(Fichier > Enregistrer sous), puis réimportez-le."
            ),
        )
    except cv_import_service.UnsupportedFileTypeError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Format de fichier non supporté. Formats acceptés : PDF, PNG, JPG, JPEG et DOCX.",
        )
    except cv_import_service.FileTooLargeError:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Le fichier dépasse la taille maximale autorisée ({0} Mo).".format(
                settings.MAX_IMPORT_FILE_SIZE_MB
            ),
        )
    except cv_import_service.EmptyExtractionError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Aucun texte n'a pu être extrait de ce fichier : il semble vide.",
        )
    except cv_import_service.CorruptedFileError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Ce fichier est illisible ou corrompu.",
        )
    except cv_import_service.TooManyPagesError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Ce document scanné dépasse la limite de {0} pages pour l'import OCR. Envoyez une version DOCX ou PDF textuel.".format(
                settings.OCR_MAX_PAGES
            ),
        )
    except cv_import_service.OcrTimeoutError:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=(
                "La reconnaissance de texte (OCR) a dépassé le délai autorisé. "
                "Réessayez avec un document plus court ou une version DOCX."
            ),
        )
    except cv_import_service.OcrBusyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Le service OCR traite déjà un document. Réessayez dans quelques instants.",
            headers={"Retry-After": "5"},
        )
    except cv_import_service.OcrUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "La reconnaissance de texte (OCR) a échoué pour ce fichier. Réessayez dans quelques "
                "instants, envoyez une version DOCX, ou saisissez vos informations manuellement."
            ),
        )

    # `build_draft` degrade gracieusement en interne (200 + ai_structured=False)
    # aussi bien quand l'IA n'est pas configuree que lorsque le texte depasse
    # PARSE_CV_MAX_INPUT_CHARS (CVTextTooLongError, jamais remontee au routeur
    # - voir services/cv_import_service.py::build_draft) : dans ces deux cas
    # AUCUN appel reseau n'a lieu, donc aucun essai ne doit etre reserve. On
    # reproduit ici la meme condition que `build_draft` (sans dupliquer sa
    # logique : PARSE_CV_MAX_INPUT_CHARS est la meme constante publique) pour
    # decider s'il faut reserver un essai avant de l'appeler.
    generation_id = str(uuid4())
    will_call_ai = ai_service.is_configured() and len(extracted.raw_text) <= ai_service.PARSE_CV_MAX_INPUT_CHARS

    if will_call_ai:
        try:
            quota_state = ai_quota_service.reserve_attempt(
                db, current_user.id, device_hash, generation_id, "cv_import"
            )
        except ai_quota_service.QuotaExceededError as exc:
            raise _quota_exceeded(exc.state)
    else:
        quota_state = ai_quota_service.peek_quota(db, current_user.id, device_hash)

    # Le contexte est pose ICI, dans la route async, avant le run_in_threadpool :
    # anyio copie le contexte courant au moment de l'appel, ce qui le propage
    # jusqu'a ai_service.parse_cv_text() execute dans le thread. Voir tokens.md §4.
    with usage_context.track(db, user_id=current_user.id, feature="import_parse"):
        draft = await run_in_threadpool(
            cv_import_service.build_draft, extracted.raw_text, extracted.ocr_document, extracted.warnings
        )

    if will_call_ai:
        # Un appel reseau a bien ete tente (voir la condition ci-dessus) :
        # l'essai reste consomme quelle que soit l'issue (succes ou echec
        # degrade a la structuration - 3_Essaies.md section 7).
        ai_quota_service.finalize_attempt(db, generation_id, "succeeded" if draft.ai_structured else "failed")

    draft.quota = QuotaRead.from_state(quota_state)
    return draft
