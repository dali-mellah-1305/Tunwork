"""Routes publiques de consultation des offres d'emploi (candidats, sans authentification)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.database import Database

from app.database import get_db
from app.schemas.job_offer import JobOfferListItem, JobOfferPublic, PaginatedJobOffersPublic
from app.services import job_offer_service

router = APIRouter(tags=["jobs"])

PAGE_SIZE_DEFAULT = 20
PAGE_SIZE_MAX = 50


@router.get("/jobs", response_model=PaginatedJobOffersPublic, summary="Parcourir les offres actives")
def list_jobs(
    page: int = Query(1, ge=1),
    page_size: int = Query(PAGE_SIZE_DEFAULT, ge=1, le=PAGE_SIZE_MAX),
    search: Optional[str] = Query(None, max_length=120),
    category: Optional[str] = Query(None),
    location: Optional[str] = Query(None, max_length=120),
    contract_type: Optional[str] = Query(None),
    db: Database = Depends(get_db),
) -> PaginatedJobOffersPublic:
    items, total = job_offer_service.list_offers_public(
        db, page, page_size, search, category, location, contract_type
    )
    return PaginatedJobOffersPublic(
        items=[JobOfferListItem.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/jobs/{offer_id}", response_model=JobOfferPublic, summary="Detail d'une offre active")
def get_job(offer_id: int, db: Database = Depends(get_db)) -> JobOfferPublic:
    try:
        offer = job_offer_service.get_offer_public(db, offer_id)
    except job_offer_service.JobOfferNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offre introuvable.")
    return JobOfferPublic.model_validate(offer)


@router.get("/job-categories", response_model=List[str], summary="Categories disponibles (calculees depuis la base)")
def list_job_categories(db: Database = Depends(get_db)) -> List[str]:
    return job_offer_service.list_categories(db)
