"""Routes d'observabilite OCR (espace administrateur).

Memes garanties que le reste de l'espace admin : `get_current_admin` protege
chaque route (401 sans session, 403 pour un non-admin). Aucune donnee de
document ni d'utilisateur n'est exposee : compteurs agreges et etat du runtime.
"""

from typing import Any, Dict

from fastapi import APIRouter, Depends

from app.api.deps import get_current_admin
from app.models_mongo.user import User
from app.services import ocr_metrics, ocr_service

router = APIRouter(prefix="/admin/ocr", tags=["admin-ocr"])


@router.get("/metrics", summary="Compteurs OCR du processus backend (depuis son demarrage)")
def get_ocr_metrics(_admin: User = Depends(get_current_admin)) -> Dict[str, Any]:
    return ocr_metrics.snapshot()


@router.get("/health", summary="Etat du runtime OCR (cache 10 s)")
def get_ocr_health(_admin: User = Depends(get_current_admin)) -> Dict[str, Any]:
    return ocr_service.runtime_health()
