"""Routes d'import d'un ancien CV (PDF/DOC/DOCX/PNG/JPG/JPEG).

- POST /cv/import/jobs + GET /cv/import/jobs/{job_id} (utilise par le frontend) :
  le pipeline s'execute en tache de fond (cv_import_jobs), borne a
  CV_IMPORT_TIMEOUT_SECONDS, et son resultat JSON est stocke dans MongoDB.
- POST /cv/import : variante synchrone historique, conservee pour compatibilite.
"""

import base64
import io
import logging
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from pymongo.database import Database
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers

from app.api.billing_security import rate_limit
from app.api.deps import get_current_user
from app.api.device import get_device_hash
from app.core.config import settings
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.ai_quota import QuotaRead
from app.schemas.cv_import import CvImportDraft, CvImportJobRead
from app.services import ai_quota_service, cv_import_jobs, cv_import_service, ocr_service, pipeline_timing
from app.services.ai import service as ai_service
from app.services.ai import usage_context

logger = logging.getLogger("tunwork.cv_import")

router = APIRouter(prefix="/cv", tags=["cv-import"])

_READ_CHUNK_SIZE = 1024 * 1024  # 1 Mo
# Sous ce budget restant, la structuration LLM n'a plus le temps d'aboutir :
# le job echoue explicitement en timeout plutot que de renvoyer un brouillon vide.
_MIN_LLM_SECONDS = 8.0


class PipelineTimeoutError(cv_import_service.CvImportError):
    """L'echeance globale du job d'import est atteinte."""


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


def _file_too_large() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
        detail="Le fichier dépasse la taille maximale autorisée ({0} Mo).".format(settings.MAX_IMPORT_FILE_SIZE_MB),
    )


def _http_error_for(exc: cv_import_service.CvImportError) -> HTTPException:
    """Traduit une erreur metier d'import en reponse HTTP (route synchrone et jobs)."""
    if isinstance(exc, cv_import_service.LegacyDocFormatError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Ce fichier .doc (Word 97-2003) n'a pas pu être lu : il est protégé par mot de passe, "
                "trop ancien ou endommagé. Enregistrez-le au format .docx ou PDF dans Word "
                "(Fichier > Enregistrer sous), puis réimportez-le."
            ),
        )
    if isinstance(exc, cv_import_service.UnsupportedFileTypeError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Format de fichier non supporté. Formats acceptés : PDF, DOC, DOCX, PNG, JPG et JPEG.",
        )
    if isinstance(exc, cv_import_service.FileTooLargeError):
        return _file_too_large()
    if isinstance(exc, cv_import_service.EmptyExtractionError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Aucun texte n'a pu être extrait de ce fichier : il semble vide.",
        )
    if isinstance(exc, cv_import_service.CorruptedFileError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Ce fichier est illisible ou corrompu.",
        )
    if isinstance(exc, cv_import_service.DocumentTooLargeError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Les pages de ce document sont trop grandes pour être analysées. "
                "Exportez-le au format A4 ou envoyez une version DOCX."
            ),
        )
    if isinstance(exc, cv_import_service.TooManyPagesError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Ce PDF dépasse la limite de {0} pages pour l'analyse OCR. Envoyez un document plus court ou une version DOCX.".format(
                settings.OCR_MAX_PAGES
            ),
        )
    if isinstance(exc, PipelineTimeoutError):
        error = cv_import_jobs.timeout_error()
        return HTTPException(status_code=error["status_code"], detail={"message": error["message"], "reason": "timeout"})
    if isinstance(exc, cv_import_service.OcrTimeoutError):
        return HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=(
                "La reconnaissance de texte (OCR) a dépassé le délai autorisé. "
                "Réessayez avec un document plus court ou une version DOCX."
            ),
        )
    if isinstance(exc, cv_import_service.OcrBusyError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Le service OCR traite déjà un document. Réessayez dans quelques instants.",
            headers={"Retry-After": "5"},
        )
    if isinstance(exc, cv_import_service.OcrUnavailableError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "La reconnaissance de texte (OCR) a échoué pour ce fichier. Réessayez dans quelques "
                "instants, envoyez une version DOCX, ou saisissez vos informations manuellement."
            ),
        )
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erreur d'import inattendue.")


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


async def _admit_and_read(file: UploadFile, db: Database, current_user: User, device_hash: str) -> bytes:
    """Admission (debit, quota) puis lecture bornee de l'upload, AVANT toute extraction.

    L'OCR n'a qu'un seul slot CPU : un compte (ou un script) ne doit pas pouvoir
    le monopoliser, ni declencher un OCR complet pour une requete qui sera
    ensuite refusee par le quota.
    """
    if settings.CV_IMPORT_RATE_LIMIT_PER_MINUTE > 0:
        rate_limit(db, "cv-import:{0}".format(current_user.id), settings.CV_IMPORT_RATE_LIMIT_PER_MINUTE, 60)
    if settings.CV_IMPORT_DEVICE_RATE_LIMIT_PER_MINUTE > 0:
        rate_limit(
            db, "cv-import-device:{0}".format(device_hash), settings.CV_IMPORT_DEVICE_RATE_LIMIT_PER_MINUTE, 60
        )
    if ai_service.is_configured():
        # Simple filtre : `reserve_attempt` (plus bas) reste la garantie atomique.
        admission_state = ai_quota_service.peek_quota(db, current_user.id, device_hash)
        if admission_state.remaining <= 0:
            raise _quota_exceeded(admission_state)

    try:
        return await _read_limited_upload(file, settings.MAX_IMPORT_FILE_SIZE_MB * 1024 * 1024)
    except cv_import_service.FileTooLargeError:
        raise _file_too_large()


def _structure_draft(
    db: Database, user_id: int, device_hash: str, extracted: cv_import_service.ExtractedDocument
) -> CvImportDraft:
    """Reservation d'un essai, structuration LLM (un appel, une relance au plus), quota.

    `build_draft` degrade gracieusement en interne (ai_structured=False) aussi
    bien quand l'IA n'est pas configuree que lorsque le texte depasse
    PARSE_CV_MAX_INPUT_CHARS : dans ces deux cas AUCUN appel reseau n'a lieu,
    donc aucun essai ne doit etre reserve. Synchrone : execute dans un thread.
    """
    generation_id = str(uuid4())
    will_call_ai = ai_service.is_configured() and len(extracted.raw_text) <= ai_service.PARSE_CV_MAX_INPUT_CHARS

    if will_call_ai:
        try:
            quota_state = ai_quota_service.reserve_attempt(db, user_id, device_hash, generation_id, "cv_import")
        except ai_quota_service.QuotaExceededError as exc:
            raise _quota_exceeded(exc.state)
    else:
        quota_state = ai_quota_service.peek_quota(db, user_id, device_hash)

    # Contexte pose dans le thread qui appelle l'IA (voir tokens.md §4).
    with usage_context.track(db, user_id=user_id, feature="import_parse"):
        draft = cv_import_service.build_draft(extracted.raw_text, extracted.ocr_document, extracted.warnings)

    if will_call_ai:
        # Un appel reseau a bien ete tente : l'essai reste consomme quelle que
        # soit l'issue (succes ou echec degrade - 3_Essaies.md section 7).
        ai_quota_service.finalize_attempt(db, generation_id, "succeeded" if draft.ai_structured else "failed")

    draft.quota = QuotaRead.from_state(quota_state)
    if extracted.photo_jpeg:
        draft.photo_data_url = "data:image/jpeg;base64," + base64.b64encode(extracted.photo_jpeg).decode("ascii")
    return draft


@router.post(
    "/import",
    response_model=CvImportDraft,
    summary="Importer un ancien CV de facon synchrone (PDF, DOC, DOCX, PNG, JPG, JPEG)",
)
async def import_cv(
    request: Request,
    file: UploadFile = File(...),
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
    device_hash: str = Depends(get_device_hash),
) -> CvImportDraft:
    # Identifiant de correlation : propage au runtime OCR (X-Request-Id) et aux
    # logs. Pose dans la route async, avant le run_in_threadpool (le contexte
    # est copie vers le thread).
    ocr_service.set_request_id(uuid4().hex)
    content = await _admit_and_read(file, db, current_user, device_hash)

    # extract_document() et _structure_draft() sont synchrones et longues (OCR,
    # appel HTTP au service IA) : run_in_threadpool les sort de la boucle
    # d'evenements pour que le serveur reste reactif pendant l'import.
    try:
        # Contexte copie vers le thread : tokens de l'OCR par vision rattaches au candidat.
        with usage_context.track(db, user_id=current_user.id, feature="import_ocr"):
            extracted = await run_in_threadpool(cv_import_service.extract_document, file, content)
    except cv_import_service.CvImportError as exc:
        raise _http_error_for(exc)

    # Le navigateur a abandonne pendant l'OCR (onglet ferme, timeout client) :
    # ne reserve aucun essai et n'appelle pas l'IA pour un resultat que
    # personne ne recevra.
    if await request.is_disconnected():
        logger.info("cv_import client_disconnected after_ocr rid=%s", ocr_service.current_request_id())
        raise HTTPException(status_code=status.HTTP_408_REQUEST_TIMEOUT, detail="Requête interrompue.")

    return await run_in_threadpool(_structure_draft, db, current_user.id, device_hash, extracted)


@router.post(
    "/import/jobs",
    response_model=CvImportJobRead,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Lancer l'import d'un ancien CV en tache de fond (renvoie un job_id)",
)
async def create_import_job(
    file: UploadFile = File(...),
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
    device_hash: str = Depends(get_device_hash),
) -> CvImportJobRead:
    request_id = uuid4().hex
    ocr_service.set_request_id(request_id)
    content = await _admit_and_read(file, db, current_user, device_hash)
    # Controles rapides (type, signature, taille) en synchrone : un fichier
    # refuse l'est immediatement, sans creer de job.
    try:
        cv_import_service.validate_upload(file, content)
    except cv_import_service.CvImportError as exc:
        raise _http_error_for(exc)

    job = cv_import_jobs.create(db, current_user.id)
    cv_import_jobs.submit(
        _run_import_job, db, job["_id"], current_user.id, device_hash,
        file.content_type, file.filename, content, request_id,
    )
    return CvImportJobRead.from_document(job)


@router.get(
    "/import/jobs/{job_id}",
    response_model=CvImportJobRead,
    summary="Statut et resultat d'un job d'import",
)
def get_import_job(
    job_id: str,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CvImportJobRead:
    job = cv_import_jobs.get(db, job_id, current_user.id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Import introuvable.")
    return CvImportJobRead.from_document(job)


def _check_budget(min_seconds: float = 0.0) -> None:
    remaining = pipeline_timing.remaining_seconds()
    if remaining is not None and remaining <= min_seconds:
        raise PipelineTimeoutError()


def _job_error(exc: HTTPException) -> dict:
    detail = exc.detail
    if isinstance(detail, dict):
        return {
            "status_code": exc.status_code,
            "message": str(detail.get("message", "")),
            "reason": detail.get("reason"),
            "quota": detail.get("quota"),
        }
    return {"status_code": exc.status_code, "message": str(detail)}


def _run_import_job(
    db: Database,
    job_id: str,
    user_id: int,
    device_hash: str,
    content_type: str,
    filename: str,
    content: bytes,
    request_id: str,
) -> None:
    """Pipeline complet d'un job (thread du pool) ; ne leve jamais."""
    ocr_service.set_request_id(request_id)
    job = {"deadline_at": None}
    try:
        job = db[cv_import_jobs.COLLECTION].find_one({"_id": job_id}) or job
    except Exception:  # pragma: no cover - base indisponible
        logger.warning("cv_import job_unreadable rid=%s", request_id)
        return
    budget = cv_import_jobs.remaining_seconds(job) if job.get("deadline_at") else settings.CV_IMPORT_TIMEOUT_SECONDS
    with pipeline_timing.track(budget) as timings:
        outcome = "done"
        try:
            if budget <= 0 or not cv_import_jobs.mark_running(db, job_id):
                outcome = "expired"
                return
            upload = UploadFile(
                file=io.BytesIO(b""), filename=filename, headers=Headers({"content-type": content_type or ""})
            )
            with usage_context.track(db, user_id=user_id, feature="import_ocr"):
                extracted = cv_import_service.extract_document(upload, content)
            _check_budget(_MIN_LLM_SECONDS)
            draft = _structure_draft(db, user_id, device_hash, extracted)
            _check_budget()
            with pipeline_timing.stage("mongo"):
                if not cv_import_jobs.complete(db, job_id, draft.model_dump(mode="json")):
                    outcome = "late"  # deja passe en timeout a la lecture : resultat ignore
        except cv_import_service.CvImportError as exc:
            outcome = "error"
            cv_import_jobs.fail(db, job_id, _job_error(_http_error_for(exc)))
        except HTTPException as exc:  # quota epuise entre l'admission et la reservation
            outcome = "error"
            cv_import_jobs.fail(db, job_id, _job_error(exc))
        except Exception as exc:
            # Type seulement : un message d'exception peut contenir du contenu du CV.
            outcome = "error"
            logger.error("cv_import job_failed error_type=%s rid=%s", type(exc).__name__, request_id)
            cv_import_jobs.fail(
                db, job_id, {"status_code": 500, "message": "Une erreur interne est survenue. Merci de réessayer."}
            )
        finally:
            pipeline_timing.log_summary(outcome, request_id)
            try:
                cv_import_jobs.set_timings(db, job_id, timings.summary())
            except Exception:  # pragma: no cover - diagnostic seulement
                pass
