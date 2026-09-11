"""Routes de consommation de tokens IA (espace administrateur).

Memes garanties que le reste de l'espace admin : `get_current_admin` protege
chaque route (401 sans session, 403 pour un utilisateur non-admin), et les
agregations sont calculees par MongoDB plutot que rechargees puis sommees
cote frontend. Voir tokens.md §7.
"""

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.api.deps import get_current_admin
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.admin_ai_usage import (
    AiUsageByModelSeries,
    AiUsageCandidateRow,
    AiUsageModelRow,
    AiUsagePeriodTotals,
    AiUsageSummary,
    PaginatedAiUsageByCandidate,
)
from app.services import ai_usage_service

router = APIRouter(prefix="/admin/ai-usage", tags=["admin-ai-usage"])

PAGE_SIZE_DEFAULT = 20
PAGE_SIZE_MAX = 100


@router.get("/summary", response_model=AiUsageSummary, summary="Consommation totale de tokens IA")
def get_ai_usage_summary(
    db: Database = Depends(get_db), _admin: User = Depends(get_current_admin)
) -> AiUsageSummary:
    result = ai_usage_service.summary(db)
    return AiUsageSummary(
        today=AiUsagePeriodTotals(**result["today"]),
        month=AiUsagePeriodTotals(**result["month"]),
    )


@router.get(
    "/by-candidate",
    response_model=PaginatedAiUsageByCandidate,
    summary="Consommation de tokens IA par candidat (pagine, tri decroissant sur le mois)",
)
def get_ai_usage_by_candidate(
    page: int = Query(1, ge=1),
    page_size: int = Query(PAGE_SIZE_DEFAULT, ge=1, le=PAGE_SIZE_MAX),
    db: Database = Depends(get_db),
    _admin: User = Depends(get_current_admin),
) -> PaginatedAiUsageByCandidate:
    items, total = ai_usage_service.by_candidate(db, page, page_size)
    return PaginatedAiUsageByCandidate(
        items=[AiUsageCandidateRow(**item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/by-model", response_model=AiUsageByModelSeries, summary="Consommation de tokens IA par modele"
)
def get_ai_usage_by_model(
    db: Database = Depends(get_db), _admin: User = Depends(get_current_admin)
) -> AiUsageByModelSeries:
    items = ai_usage_service.by_model(db)
    return AiUsageByModelSeries(items=[AiUsageModelRow(**item) for item in items])
