"""Route d'import d'un ancien CV (PDF/DOCX/PNG/JPG/JPEG)."""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_current_user
from app.core.config import settings
from app.models_mongo.user import User
from app.schemas.cv_import import CvImportDraft
from app.services import cv_import_service

router = APIRouter(prefix="/cv", tags=["cv-import"])


@router.post(
    "/import",
    response_model=CvImportDraft,
    summary="Importer un ancien CV (PDF, PNG, JPG, JPEG ou DOCX)",
)
async def import_cv(file: UploadFile = File(...), current_user: User = Depends(get_current_user)) -> CvImportDraft:
    content = await file.read()

    # extract_document() et build_draft() sont synchrones et potentiellement
    # longues (OCR CPU-bound, appel HTTP au service IA) : executees telles
    # quelles dans une route async, elles bloqueraient la boucle d'evenements
    # uvicorn en entier pendant toute leur duree (plus aucune autre requete,
    # meme /api/health, ne serait servie entre-temps). run_in_threadpool les
    # delegue a un thread pour que le serveur reste reactif pendant l'import.
    try:
        extracted = await run_in_threadpool(cv_import_service.extract_document, file, content)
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
            detail="Ce document dépasse la limite de {0} pages pour l'import OCR.".format(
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

    return await run_in_threadpool(
        cv_import_service.build_draft, extracted.raw_text, extracted.ocr_document, extracted.warnings
    )
