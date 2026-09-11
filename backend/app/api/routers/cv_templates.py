"""Bibliotheque de modeles de CV (etape "Choisir le modele").

Lecture seule cote candidat : creer/desactiver un modele releve d'une
administration future (voir plan4.md §12), non developpee ici - l'ecriture
du choix se fait via `PATCH /cv/{id}/style` (app/api/routers/cv_improve.py).
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.database import Database

from app.api.deps import get_current_user
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.cv_template import CvTemplateRead, TemplateAudienceGroupRead, TemplateRecommendationRead
from app.services import cv_service, cv_template_catalog

router = APIRouter(prefix="/cv-templates", tags=["cv-templates"])


@router.get(
    "/audience-groups",
    response_model=List[TemplateAudienceGroupRead],
    summary="Lister les categories de profil (filtres de la bibliotheque)",
)
def list_audience_groups(current_user: User = Depends(get_current_user)) -> List[TemplateAudienceGroupRead]:
    """Categories servies par l'API pour que le filtrage reste pilote par la
    donnee : l'interface n'a aucune liste de categories en dur, et les
    `audience_groups` de chaque modele sont directement comparables a ces ids."""
    del current_user  # authentification requise, catalogue commun a tous
    return [TemplateAudienceGroupRead.model_validate(group) for group in cv_template_catalog.audience_groups()]


@router.get("", response_model=List[CvTemplateRead], summary="Lister les modeles de CV disponibles")
def list_cv_templates(
    include_id: Optional[str] = Query(
        None, description="Modele a inclure meme s'il est desactive (deja choisi par le CV en cours d'edition)."
    ),
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[CvTemplateRead]:
    del current_user  # authentification requise, sans filtrage par utilisateur : le catalogue est commun
    entries = cv_template_catalog.list_templates(db, include_id=include_id)
    return [CvTemplateRead.model_validate(entry) for entry in entries]


@router.get(
    "/recommendation",
    response_model=Optional[TemplateRecommendationRead],
    summary="Recommander un modele pour un CV donne",
)
def recommend_cv_template(
    cv_id: int,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Optional[TemplateRecommendationRead]:
    try:
        cv = cv_service.get_cv_owned(db, cv_id, current_user.id)
    except cv_service.CvNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CV introuvable.")

    result = cv_template_catalog.recommend(db, cv)
    if result is None:
        return None
    entry, reason = result
    return TemplateRecommendationRead(template=CvTemplateRead.model_validate(entry), reason=reason)
