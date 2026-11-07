"""Routes du backend Cavi (`/api/resume/*`, `/api/ats/evaluate`) servies par TunWork.

Memes chemins et memes contrats JSON que `cavi/backend`, avec les regles
communes de l'application : session obligatoire, quota de generations partage
avec `/cv/{id}/compose`, suivi des tokens, 503 explicite si l'IA ne repond pas.
Aucune route n'ecrit dans un CV : le frontend applique ou non le resultat.

Routes de compatibilite sans client dans ce depot : leur suppression est
soumise a decision (voir agent_api_cavi_new_architecture.md section 24).
"""
from uuid import uuid4

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.api.deps import get_current_user
from app.api.device import get_device_hash
from app.api.routers.ai import _quota_exceeded, _unavailable, text_rate_limit
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.cavi_api import AtsScoreResponse, ImproveTextRequest, ImproveTextResponse, PromptRequest, ResumeData
from app.services import ai_quota_service, cavi_api_service, cv_proposal_service
from app.services.ai import service as ai
from app.services.ai import usage_context

router = APIRouter(tags=["cavi"])


@router.post("/resume/generate", response_model=ResumeData, deprecated=True,
             summary="Générer un CV structuré depuis un prompt (Cavi)")
def generate_resume(
    payload: PromptRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
    device_hash: str = Depends(get_device_hash),
) -> ResumeData:
    if not ai.is_configured():
        raise _unavailable()
    generation_id = str(uuid4())
    try:
        ai_quota_service.reserve_attempt(db, current_user.id, device_hash, generation_id, "generate")
    except ai_quota_service.QuotaExceededError as exc:
        raise _quota_exceeded(exc.state)
    outcome = "failed"
    try:
        with usage_context.track(db, user_id=current_user.id, feature="generate"):
            resume = cavi_api_service.generate_resume(payload)
        outcome = "succeeded"
        return resume
    except ai.AIServiceUnavailableError:
        raise _unavailable()
    finally:
        ai_quota_service.finalize_attempt(db, generation_id, outcome)


@router.post("/resume/improve-text", response_model=ImproveTextResponse, deprecated=True,
             summary="Améliorer un texte ou une puce avec l'IA (Cavi)")
def improve_text(
    payload: ImproveTextRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ImproveTextResponse:
    # Micro-action : pas d'essai de generation consomme, mais un debit borne par utilisateur.
    text_rate_limit(db, current_user)
    try:
        with usage_context.track(db, user_id=current_user.id, feature="rewrite"):
            improved = cavi_api_service.improve_text(payload.text, payload.type, payload.tone)
    except ai.AIServiceUnavailableError:
        raise _unavailable()
    return ImproveTextResponse(
        original=payload.text,
        improved=improved,
        warnings=cv_proposal_service.invented_facts(payload.text, improved),
    )


@router.post("/ats/evaluate", response_model=AtsScoreResponse, deprecated=True,
             summary="Évaluer le score ATS d'un CV (Cavi)")
def evaluate_ats(resume: ResumeData, current_user: User = Depends(get_current_user)) -> AtsScoreResponse:
    return cavi_api_service.evaluate_ats(resume)
