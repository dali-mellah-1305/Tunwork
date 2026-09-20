"""Workflow Cavi intégré aux routes et à l'authentification TunWork."""
from uuid import uuid4
import json
from pydantic import BaseModel, Field, ValidationError, field_validator
from fastapi import APIRouter, Depends, HTTPException
from app.api.deps import get_current_user
from app.api.device import get_device_hash
from app.api.routers.ai import _get_owned_cv, _quota_exceeded, _unavailable
from app.database import get_db
from app.schemas.cv import CvRead
from app.schemas.ai_quota import QuotaRead
from app.schemas.cv_workspace import WorkspaceApply, WorkspaceGenerate
from app.services import cv_service, cv_workspace_service, ai_quota_service
from app.services.ai import service as ai, usage_context

router = APIRouter(prefix='/cv', tags=['cv-workspace'])


class JsonImport(BaseModel):
    text: str = Field(max_length=8000000)

    @field_validator('text')
    @classmethod
    def limit_utf8_size(cls, value):
        if len(value.encode('utf-8')) > 8000000:
            raise ValueError('Le fichier dépasse 8 Mo.')
        return value


@router.post('/{cv_id}/import-json')
def import_json(cv_id: int, payload: JsonImport, db=Depends(get_db), user=Depends(get_current_user)):
    from app.services.cavi_import import from_json
    cv = _get_owned_cv(db, cv_id, user)
    try:
        data = json.loads(payload.text)
        content = from_json(data)
    except (ValueError, ValidationError, KeyError, TypeError, AttributeError):
        raise HTTPException(422, 'Sauvegarde invalide ou incompatible. Vérifiez les champs et les dates du fichier.')
    warnings = []
    personal = data.get('personalInfo') if isinstance(data, dict) else None
    photo = personal.get('photoUrl') if isinstance(personal, dict) else None
    if isinstance(photo, str) and photo and not photo.startswith('data:'):
        warnings.append('La photo liée à une URL externe doit être ajoutée depuis Informations personnelles.')
    return {'content': content.model_dump(mode='json', exclude_unset=True),
            'expected_updated_at': cv.updated_at, 'warnings': warnings}


@router.get('/{cv_id}/compose/quota', response_model=QuotaRead)
def compose_quota(cv_id: int, db=Depends(get_db), user=Depends(get_current_user),
                  device_hash=Depends(get_device_hash)):
    _get_owned_cv(db, cv_id, user)
    return QuotaRead.from_state(ai_quota_service.peek_quota(db, user.id, device_hash, 'generate'))


@router.post('/{cv_id}/compose')
def compose(cv_id: int, payload: WorkspaceGenerate, db=Depends(get_db),
            user=Depends(get_current_user), device_hash=Depends(get_device_hash)):
    cv = _get_owned_cv(db, cv_id, user)
    if not ai.is_configured():
        raise _unavailable()
    generation_id = str(uuid4())
    try:
        ai_quota_service.reserve_attempt(db, user.id, device_hash, generation_id, 'generate')
    except ai_quota_service.QuotaExceededError as exc:
        raise _quota_exceeded(exc.state)
    outcome = 'failed'
    try:
        with usage_context.track(db, user_id=user.id, feature='generate', cv_id=cv.id):
            content = cv_workspace_service.generate(cv, payload)
        outcome = 'succeeded'
        return {'content': content.model_dump(mode='json', exclude_unset=True),
                'expected_updated_at': cv.updated_at,
                'quota': QuotaRead.from_state(ai_quota_service.peek_quota(db, user.id, device_hash, 'generate'))}
    except ai.AIServiceUnavailableError:
        raise _unavailable()
    finally:
        ai_quota_service.finalize_attempt(db, generation_id, outcome)


@router.put('/{cv_id}/content', response_model=CvRead)
def apply_content(cv_id: int, payload: WorkspaceApply, db=Depends(get_db), user=Depends(get_current_user)):
    cv = _get_owned_cv(db, cv_id, user)
    try:
        result = cv_workspace_service.apply(db, cv, payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if result is None:
        raise HTTPException(409, 'Le CV a changé depuis cet aperçu. Régénérez la proposition ou réimportez le fichier.')
    return cv_service.to_read_model(result)
