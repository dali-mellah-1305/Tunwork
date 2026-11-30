"""Routes IA : generation/amelioration de contenu de CV.

Toutes retournent uniquement des *suggestions* : rien n'est jamais ecrit
directement dans un CV depuis ce routeur, l'acceptation reste une action
explicite du candidat cote frontend.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.database import Database

from app.api.ai_errors import ai_unavailable as _unavailable, quota_exceeded as _quota_exceeded
from app.api.billing_security import rate_limit
from app.api.deps import get_current_user
from app.core.config import settings
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.ai import (
    AiExperienceImproveRequest,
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


def _get_owned_cv(db: Database, cv_id: int, current_user: User):
    try:
        return cv_service.get_cv_or_404(db, cv_id, current_user.id)
    except cv_service.CvNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CV introuvable.")


def text_rate_limit(db: Database, user: User) -> None:
    """Debit borne des appels IA "texte court" (budget partage entre toutes ces routes)."""
    if settings.AI_TEXT_RATE_LIMIT_PER_MINUTE > 0:
        rate_limit(db, "ai-text:{0}".format(user.id), settings.AI_TEXT_RATE_LIMIT_PER_MINUTE, 60)


@router.get("/status", response_model=AiStatus, summary="Etat du service IA")
def get_status(current_user: User = Depends(get_current_user)) -> AiStatus:
    return AiStatus(configured=ai_service.is_configured())


@router.post("/summary", response_model=AiSuggestionResponse, summary="Générer/améliorer le résumé professionnel")
def generate_summary(
    payload: AiSummaryRequest, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> AiSuggestionResponse:
    cv = _get_owned_cv(db, payload.cv_id, current_user)
    text_rate_limit(db, current_user)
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
    text_rate_limit(db, current_user)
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
    text_rate_limit(db, current_user)
    try:
        with usage_context.track(db, user_id=current_user.id, feature="experience_improve"):
            suggestion = ai_service.improve_experience(
                payload.job_title, payload.company, payload.description, payload.missions, payload.achievements
            )
    except ai_service.AIServiceUnavailableError:
        raise _unavailable()
    return AiSuggestionResponse(suggestion=suggestion)
