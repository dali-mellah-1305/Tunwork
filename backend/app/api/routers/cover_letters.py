"""Routes des lettres de motivation (espace candidat, authentification requise).

Ordre d'une generation : validation (Pydantic) -> propriete du CV / existence de
l'offre (404 sans consommer d'essai) -> service IA configure -> reservation du
quota -> appel IA -> finalisation du quota -> persistance. Les retouches courtes
ne consomment pas d'essai : seulement le debit borne par minute (`text_rate_limit`).

Jamais journalise : contenu du CV, de l'offre, de la lettre, prompt ou reponse IA.
"""

from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pymongo.database import Database

from app.api.ai_errors import ai_unavailable, quota_exceeded
from app.api.deps import get_current_user
from app.api.device import get_device_hash
from app.api.routers.ai import text_rate_limit
from app.database import get_db
from app.models_mongo.cover_letter import CoverLetter
from app.models_mongo.cv import Cv
from app.models_mongo.user import User
from app.schemas.ai_quota import QuotaRead
from app.schemas.cover_letter import (
    CoverLetterGenerateRequest,
    CoverLetterGenerateResponse,
    CoverLetterList,
    CoverLetterListItem,
    CoverLetterRead,
    CoverLetterRefineRequest,
    CoverLetterRefineResponse,
    CoverLetterUpdate,
    LetterExportFormat,
)
from app.services import ai_quota_service, cover_letter_export_service, cover_letter_service, cv_service
from app.services.ai import cover_letter_ai, usage_context
from app.services.ai import service as ai_service
from app.services.cover_letter_context import JobTarget, build_context, sender_snapshot, target_from_params

router = APIRouter(prefix="/cover-letters", tags=["cover-letters"])

QUOTA_ENDPOINT = "cover_letter"


def _owned_cv(db: Database, cv_id: int, user: User) -> Cv:
    try:
        return cv_service.get_cv_or_404(db, cv_id, user.id)
    except cv_service.CvNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CV introuvable.")


def _optional_cv(db: Database, cv_id: Optional[int], user: User) -> Optional[Cv]:
    """CV de la lettre s'il existe encore (il peut avoir ete supprime depuis la generation)."""
    if cv_id is None:
        return None
    try:
        return cv_service.get_cv_or_404(db, cv_id, user.id)
    except cv_service.CvNotFoundError:
        return None


def _owned_letter(db: Database, letter_id: int, user: User) -> CoverLetter:
    try:
        return cover_letter_service.get_letter_or_404(db, letter_id, user.id)
    except cover_letter_service.CoverLetterNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lettre introuvable.")


def _target(db: Database, params: CoverLetterGenerateRequest) -> JobTarget:
    try:
        return cover_letter_service.resolve_target(db, params)
    except cover_letter_service.JobTargetNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offre introuvable.")


@router.post(
    "/generate",
    response_model=CoverLetterGenerateResponse,
    summary="Générer une lettre de motivation (ou la régénérer)",
)
def generate_letter(
    payload: CoverLetterGenerateRequest,
    request: Request,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
    device_hash: str = Depends(get_device_hash),
) -> CoverLetterGenerateResponse:
    cv = _owned_cv(db, payload.cv_id, current_user)
    target = _target(db, payload)
    existing = _owned_letter(db, payload.letter_id, current_user) if payload.letter_id is not None else None
    if existing is None:
        try:
            cover_letter_service.ensure_can_create(db, current_user.id)
        except cover_letter_service.CoverLetterLimitError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Vous avez atteint le nombre maximal de lettres enregistrées ({0}). "
                "Supprimez-en pour en créer de nouvelles.".format(exc.args[0]),
            )

    # Avant toute reservation : sans palier configure aucun appel reseau n'a lieu, donc aucun essai consomme.
    if not ai_service.is_configured():
        raise ai_unavailable()

    generation_id = str(uuid4())
    try:
        quota_state = ai_quota_service.reserve_attempt(
            db, current_user.id, device_hash, generation_id, QUOTA_ENDPOINT
        )
    except ai_quota_service.QuotaExceededError as exc:
        raise quota_exceeded(exc.state)

    try:
        context = build_context(cv, target, payload)
        with usage_context.track(db, user_id=current_user.id, feature="cover_letter", cv_id=cv.id):
            content = cover_letter_ai.generate(context)
    except ai_service.AIServiceUnavailableError:
        # Le fournisseur a ete contacte : des tokens ont pu etre factures, l'essai reste consomme.
        ai_quota_service.finalize_attempt(db, generation_id, "failed")
        raise ai_unavailable()
    ai_quota_service.finalize_attempt(db, generation_id, "succeeded")

    sender = sender_snapshot(cv)
    if existing is not None:
        letter = cover_letter_service.replace_generated(db, existing, payload, target, sender, content)
    else:
        letter = cover_letter_service.create_letter(db, current_user.id, payload, target, sender, content)
    return CoverLetterGenerateResponse(
        letter=CoverLetterRead.model_validate(letter), quota=QuotaRead.from_state(quota_state)
    )


@router.post(
    "/{letter_id}/refine",
    response_model=CoverLetterRefineResponse,
    summary="Retoucher le texte courant (améliorer, raccourcir, développer, changer le ton)",
)
def refine_letter(
    letter_id: int,
    payload: CoverLetterRefineRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CoverLetterRefineResponse:
    letter = _owned_letter(db, letter_id, current_user)
    text_rate_limit(db, current_user)
    if not ai_service.is_configured():
        raise ai_unavailable()

    # CV et offre ne servent qu'a `improve` / `expand`, et peuvent avoir disparu depuis la generation.
    context = None
    cv_id = None
    if payload.action in ("improve", "expand"):
        cv = _optional_cv(db, letter.cv_id, current_user)
        params = cover_letter_service.params_from_letter(letter)
        try:
            target = cover_letter_service.resolve_target(db, params)
        except cover_letter_service.JobTargetNotFoundError:
            # Offre retiree depuis la generation : on retombe sur l'intitule et l'entreprise memorises.
            target = target_from_params(params)
        context = build_context(cv, target, params)
        cv_id = cv.id if cv else None

    try:
        with usage_context.track(db, user_id=current_user.id, feature="cover_letter_refine", cv_id=cv_id):
            body = cover_letter_ai.refine(payload.action, payload.tone, letter.language, payload.body, context)
    except ai_service.AIServiceUnavailableError:
        raise ai_unavailable()
    return CoverLetterRefineResponse(body=body)


@router.get("", response_model=CoverLetterList, summary="Mes lettres de motivation")
def list_letters(
    db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> CoverLetterList:
    letters = cover_letter_service.list_letters(db, current_user.id)
    return CoverLetterList(items=[CoverLetterListItem.model_validate(letter) for letter in letters])


@router.get("/{letter_id}", response_model=CoverLetterRead, summary="Détail d'une lettre")
def get_letter(
    letter_id: int, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> CoverLetterRead:
    return CoverLetterRead.model_validate(_owned_letter(db, letter_id, current_user))


@router.put("/{letter_id}", response_model=CoverLetterRead, summary="Enregistrer la version modifiée")
def update_letter(
    letter_id: int,
    payload: CoverLetterUpdate,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CoverLetterRead:
    letter = _owned_letter(db, letter_id, current_user)
    return CoverLetterRead.model_validate(cover_letter_service.update_content(db, letter, payload))


@router.delete("/{letter_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer une lettre")
def delete_letter(
    letter_id: int, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> Response:
    cover_letter_service.delete_letter(db, _owned_letter(db, letter_id, current_user))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{letter_id}/export", summary="Exporter la version enregistrée (PDF ou DOCX)")
async def export_letter(
    letter_id: int,
    format: LetterExportFormat,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    letter = _owned_letter(db, letter_id, current_user)
    try:
        content, media_type, filename = await cover_letter_export_service.export_letter(letter, format)
    except cover_letter_export_service.CoverLetterExportError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="L'export de la lettre est momentanément indisponible.",
        )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": 'attachment; filename="{0}"'.format(filename)},
    )
