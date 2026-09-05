"""Routes admin de gestion des offres d'emploi scrapees."""

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.database import Database

from app.api.deps import get_current_admin
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.job_offer import JobOfferAdminRead, JobOfferUpdate, PaginatedJobOffersAdmin
from app.services import job_offer_service

router = APIRouter(prefix="/admin/jobs", tags=["admin-jobs"])

PAGE_SIZE_DEFAULT = 20
PAGE_SIZE_MAX = 100


@router.get("", response_model=PaginatedJobOffersAdmin, summary="Lister les offres (pagine, filtres)")
def list_jobs(
    page: int = Query(1, ge=1),
    page_size: int = Query(PAGE_SIZE_DEFAULT, ge=1, le=PAGE_SIZE_MAX),
    search: Optional[str] = Query(None, max_length=120),
    category: Optional[str] = Query(None),
    source: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    db: Database = Depends(get_db),
    _admin: User = Depends(get_current_admin),
) -> PaginatedJobOffersAdmin:
    items, total = job_offer_service.list_offers_admin(
        db, page, page_size, search, category, source, status_filter, date_from, date_to
    )
    return PaginatedJobOffersAdmin(
        items=[JobOfferAdminRead.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/categories",
    response_model=List[str],
    summary="Categories distinctes (toutes offres, pour le filtre admin)",
)
def list_job_categories(db: Database = Depends(get_db), _admin: User = Depends(get_current_admin)) -> List[str]:
    # Doit rester declaree AVANT `/{offer_id}` : sinon Starlette matcherait
    # "categories" comme un `offer_id` (echec de conversion en int -> 422)
    # plutot que de retomber sur cette route.
    return job_offer_service.list_categories_admin(db)


@router.get("/{offer_id}", response_model=JobOfferAdminRead, summary="Detail d'une offre")
def get_job(
    offer_id: int, db: Database = Depends(get_db), _admin: User = Depends(get_current_admin)
) -> JobOfferAdminRead:
    try:
        offer = job_offer_service.get_offer(db, offer_id)
    except job_offer_service.JobOfferNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offre introuvable.")
    return JobOfferAdminRead.model_validate(offer)


@router.patch("/{offer_id}", response_model=JobOfferAdminRead, summary="Editer une offre")
def update_job(
    offer_id: int,
    payload: JobOfferUpdate,
    db: Database = Depends(get_db),
    _admin: User = Depends(get_current_admin),
) -> JobOfferAdminRead:
    try:
        offer = job_offer_service.update_offer(db, offer_id, payload)
    except job_offer_service.JobOfferNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offre introuvable.")
    return JobOfferAdminRead.model_validate(offer)


@router.delete("/{offer_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer une offre")
def delete_job(
    offer_id: int, db: Database = Depends(get_db), _admin: User = Depends(get_current_admin)
) -> None:
    try:
        job_offer_service.delete_offer(db, offer_id)
    except job_offer_service.JobOfferNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offre introuvable.")
