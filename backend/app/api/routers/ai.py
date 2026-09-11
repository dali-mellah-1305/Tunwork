"""Routes IA : generation/amelioration de contenu de CV.

Toutes retournent uniquement des *suggestions* : rien n'est jamais ecrit
directement dans un CV depuis ce routeur, l'acceptation reste une action
explicite du candidat cote frontend.
"""

from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pymongo.database import Database

from app.api.deps import get_current_user
from app.api.device import get_device_hash
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.ai import (
    AiExperienceImproveRequest,
    AiGenerateRequest,
    AiGenerateResponse,
    AiGenerateSuggestion,
    AiRewriteRequest,
    AiStatus,
    AiSummaryRequest,
    AiSuggestionResponse,
)
from app.schemas.ai_quota import QuotaRead
from app.services import ai_quota_service, cv_service
from app.services.ai import service as ai_service
from app.services.ai import usage_context

router = APIRouter(prefix="/ai", tags=["ai"])

# Voir cv_improve.py::GENERATION_ID_HEADER pour le detail de l'idempotence.
GENERATION_ID_HEADER = "X-Generation-Id"


def _get_owned_cv(db: Database, cv_id: int, current_user: User):
    try:
        return cv_service.get_cv_or_404(db, cv_id, current_user.id)
    except cv_service.CvNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CV introuvable.")


def _unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Le service IA est momentanément indisponible.",
    )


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


@router.get("/status", response_model=AiStatus, summary="Etat du service IA")
def get_status(current_user: User = Depends(get_current_user)) -> AiStatus:
    return AiStatus(configured=ai_service.is_configured())


@router.post("/summary", response_model=AiSuggestionResponse, summary="Générer/améliorer le résumé professionnel")
def generate_summary(
    payload: AiSummaryRequest, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> AiSuggestionResponse:
    cv = _get_owned_cv(db, payload.cv_id, current_user)
    profile_text = ai_service.build_profile_text(cv, cv.target_job_title, cv.target_sector, cv.target_job_description)
    try:
        with usage_context.track(db, user_id=current_user.id, feature="summary", cv_id=payload.cv_id):
            suggestion = ai_service.generate_summary(profile_text, payload.style)
    except ai_service.AIServiceUnavailableError:
        raise _unavailable()
    return AiSuggestionResponse(suggestion=suggestion)


@router.post("/rewrite", response_model=AiSuggestionResponse, summary="Reformuler un texte")
def rewrite(
    payload: AiRewriteRequest, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> AiSuggestionResponse:
    try:
        with usage_context.track(db, user_id=current_user.id, feature="rewrite"):
            suggestion = ai_service.rewrite_text(payload.text, payload.action, payload.context)
    except ai_service.AIServiceUnavailableError:
        raise _unavailable()
    return AiSuggestionResponse(suggestion=suggestion)


@router.post(
    "/experience/improve", response_model=AiSuggestionResponse, summary="Améliorer une description d'expérience"
)
def improve_experience(
    payload: AiExperienceImproveRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AiSuggestionResponse:
    try:
        with usage_context.track(db, user_id=current_user.id, feature="experience_improve"):
            suggestion = ai_service.improve_experience(
                payload.job_title, payload.company, payload.description, payload.missions, payload.achievements
            )
    except ai_service.AIServiceUnavailableError:
        raise _unavailable()
    return AiSuggestionResponse(suggestion=suggestion)


@router.post("/generate", response_model=AiGenerateResponse, summary="Assistant IA guidé")
def generate(
    payload: AiGenerateRequest,
    request: Request,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
    device_hash: str = Depends(get_device_hash),
) -> AiGenerateResponse:
    cv = _get_owned_cv(db, payload.cv_id, current_user)

    # Aucun palier configure -> aucun appel reseau (voir
    # ai_service._complete_with_model) : pas d'essai a reserver.
    if not ai_service.is_configured():
        raise _unavailable()

    generation_id = request.headers.get(GENERATION_ID_HEADER) or str(uuid4())
    try:
        quota_state = ai_quota_service.reserve_attempt(db, current_user.id, device_hash, generation_id, "generate")
    except ai_quota_service.QuotaExceededError as exc:
        raise _quota_exceeded(exc.state)

    try:
        with usage_context.track(db, user_id=current_user.id, feature="generate", cv_id=payload.cv_id):
            suggestions, flags = ai_service.generate_suggestions(
                cv, payload.target_job_title, payload.sector, payload.target_job_description, payload.style
            )
    except ai_service.AIServiceUnavailableError:
        ai_quota_service.finalize_attempt(db, generation_id, "failed")
        raise _unavailable()

    ai_quota_service.finalize_attempt(db, generation_id, "succeeded")

    return AiGenerateResponse(
        suggestions=[AiGenerateSuggestion(**item) for item in suggestions],
        flags=flags,
        quota=QuotaRead.from_state(quota_state),
    )
