"""Routes CV : creation, lecture, mise a jour, suppression, duplication."""

from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from pymongo.database import Database

from app.api.deps import get_current_user
from app.core.config import settings
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.ats import AtsAnalysisRequest, AtsAnalysisResponse
from app.schemas.cv import CvCreate, CvListItem, CvRead, CvUpdate, PhotoUploadResponse
from app.schemas.job import RecommendedJob
from app.services import ats_service, cv_export_service, cv_photo_service, cv_service, job_matching
from app.services.cv_export_service import CvExportFormat

router = APIRouter(prefix="/cv", tags=["cv"])


def _get_owned_cv(db: Database, cv_id: int, current_user: User):
    try:
        return cv_service.get_cv_or_404(db, cv_id, current_user.id)
    except cv_service.CvNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CV introuvable.")


@router.get("", response_model=List[CvListItem], summary="Lister mes CV")
def list_my_cvs(
    db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> List[CvListItem]:
    cvs = cv_service.list_cvs(db, current_user.id)
    return [cv_service.to_list_item(cv) for cv in cvs]


@router.post("", response_model=CvRead, status_code=status.HTTP_201_CREATED, summary="Creer un CV")
def create_my_cv(
    payload: CvCreate, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> CvRead:
    cv = cv_service.create_cv(db, current_user.id, payload)
    first, _, last = current_user.full_name.strip().partition(' ')
    if len(first) > 80 or len(last) > 80:
        first, last = current_user.full_name[:80], current_user.full_name[80:]
    cv = cv_service.update_cv(db, cv, CvUpdate(first_name=first, last_name=last, email=current_user.email))
    return cv_service.to_read_model(cv)


@router.get("/{cv_id}", response_model=CvRead, summary="Recuperer un CV")
def read_my_cv(
    cv_id: int, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> CvRead:
    cv = _get_owned_cv(db, cv_id, current_user)
    return cv_service.to_read_model(cv)


@router.patch("/{cv_id}", response_model=CvRead, summary="Mettre a jour un CV")
def update_my_cv(
    cv_id: int,
    payload: CvUpdate,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CvRead:
    cv = _get_owned_cv(db, cv_id, current_user)
    cv = cv_service.update_cv(db, cv, payload)
    return cv_service.to_read_model(cv)


@router.delete("/{cv_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer un CV")
def delete_my_cv(
    cv_id: int, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> None:
    cv = _get_owned_cv(db, cv_id, current_user)
    cv_service.delete_cv(db, cv)


@router.post("/{cv_id}/photo", response_model=PhotoUploadResponse, summary="Televerser la photo de profil")
async def upload_my_cv_photo(
    cv_id: int,
    file: UploadFile = File(...),
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PhotoUploadResponse:
    cv = _get_owned_cv(db, cv_id, current_user)
    content = await file.read()

    try:
        photo_url = cv_photo_service.save_photo(file, content)
    except cv_photo_service.InvalidPhotoTypeError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Format d'image non pris en charge (JPEG, PNG ou WEBP uniquement).",
        )
    except cv_photo_service.PhotoTooLargeError:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="La photo depasse la taille maximale autorisee ({0} Mo).".format(settings.MAX_PHOTO_SIZE_MB),
        )

    cv_photo_service.delete_photo(cv.photo_url)
    cv_service.set_photo_url(db, cv, photo_url)
    return PhotoUploadResponse(photo_url=photo_url)


@router.delete("/{cv_id}/photo", response_model=CvRead, summary="Supprimer la photo de profil")
def delete_my_cv_photo(
    cv_id: int, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> CvRead:
    cv = _get_owned_cv(db, cv_id, current_user)
    cv_photo_service.delete_photo(cv.photo_url)
    cv = cv_service.set_photo_url(db, cv, None)
    return cv_service.to_read_model(cv)


@router.post("/{cv_id}/ats-analysis", response_model=AtsAnalysisResponse, summary="Analyser la compatibilite ATS")
def analyze_my_cv_ats(
    cv_id: int,
    payload: AtsAnalysisRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AtsAnalysisResponse:
    cv = _get_owned_cv(db, cv_id, current_user)
    report = ats_service.analyze(cv, payload.job_description or "")
    return AtsAnalysisResponse(**report)


@router.get(
    "/{cv_id}/recommended-jobs",
    response_model=List[RecommendedJob],
    summary="Offres d'emploi recommandees pour ce CV",
)
def recommended_jobs_for_my_cv(
    cv_id: int, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> List[RecommendedJob]:
    cv = _get_owned_cv(db, cv_id, current_user)
    try:
        jobs = job_matching.get_recommended_jobs(cv)
    except job_matching.JobDataUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Les offres d'emploi sont temporairement indisponibles.",
        )
    return [RecommendedJob(**job) for job in jobs]


@router.get("/{cv_id}/export", summary="Exporter le CV (PDF, DOCX, PNG ou JPEG)")
async def export_my_cv(
    cv_id: int,
    format: CvExportFormat,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    cv = _get_owned_cv(db, cv_id, current_user)
    try:
        content, media_type, filename = await cv_export_service.export_cv(cv, current_user.id, format)
    except cv_export_service.CvExportTooLongError:
        # Le moteur a epuise toute son echelle d'optimisation sans que le CV
        # tienne LISIBLEMENT sur une page. Livrer quand meme reviendrait soit a
        # produire un PDF de 2 pages, soit a rogner du contenu : on demande un
        # allegement editorial a la place.
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Le contenu de ce CV ne tient pas sur une seule page A4 sans devenir illisible. "
                "Raccourcissez les descriptions les plus longues ou masquez une section, "
                "puis relancez l'export."
            ),
        )
    except cv_export_service.CvExportUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="L'export du CV est momentanément indisponible.",
        )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": 'attachment; filename="{0}"'.format(filename)},
    )


@router.post(
    "/{cv_id}/duplicate",
    response_model=CvRead,
    status_code=status.HTTP_201_CREATED,
    summary="Dupliquer un CV",
)
def duplicate_my_cv(
    cv_id: int, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> CvRead:
    cv = _get_owned_cv(db, cv_id, current_user)
    clone = cv_service.duplicate_cv(db, cv)
    return cv_service.to_read_model(clone)
