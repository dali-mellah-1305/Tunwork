"""Routes admin du scraping d'offres d'emploi.

Le scraping n'est jamais execute dans une route (voir plan_scraping.md
section 4) : `start_scraping` ne fait que valider la demande et deleguer a
`ScrapingService.start`, qui demarre un thread et rend la main immediatement
(202) - le suivi se fait par polling sur `GET /runs/{id}`.
"""

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.database import Database

from app.api.deps import get_current_admin
from app.core.config import settings
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.notification import AdminNotificationRead, PaginatedAdminNotifications
from app.schemas.scraping import (
    PaginatedScrapingRuns,
    ScrapingRunRead,
    ScrapingSourceInfo,
    ScrapingStartRequest,
    ScrapingStartResponse,
    ScrapingStartResult,
)
from app.services.scraping import notifications, repository
from app.services.scraping.repository import RunAlreadyActiveError
from app.services.scraping.runner import ScrapingService
from app.services.scraping.sources import SOURCE_REGISTRY, get_source

router = APIRouter(prefix="/admin/scraping", tags=["admin-scraping"])

PAGE_SIZE_DEFAULT = 20
PAGE_SIZE_MAX = 100

_scraping_service = ScrapingService()


@router.get("/sources", response_model=List[ScrapingSourceInfo], summary="Sources de scraping disponibles")
def list_sources(_admin: User = Depends(get_current_admin)) -> List[ScrapingSourceInfo]:
    return [ScrapingSourceInfo(slug=slug, label=get_source(slug).label) for slug in SOURCE_REGISTRY]


@router.post(
    "/start",
    response_model=ScrapingStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Demarrer un scraping (un ou plusieurs sites)",
)
def start_scraping(
    payload: ScrapingStartRequest,
    db: Database = Depends(get_db),
    admin: User = Depends(get_current_admin),
) -> ScrapingStartResponse:
    if not settings.SCRAPING_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Le scraping est desactive (SCRAPING_ENABLED=false).",
        )
    unknown_sources = [source for source in payload.sources if source not in SOURCE_REGISTRY]
    if unknown_sources:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source de scraping inconnue : {0}.".format(", ".join(unknown_sources)),
        )

    if payload.period_mode == "today":
        start_date: Optional[date] = date.today()
        end_date: Optional[date] = date.today()
    else:
        start_date, end_date = payload.start_date, payload.end_date

    # Un site deja en cours (verrou anti-concurrence, voir repository.start_run)
    # ne doit pas empecher les autres sites selectionnes de demarrer : chaque
    # site est demarre independamment, son propre echec reste local a lui.
    results: List[ScrapingStartResult] = []
    for source_slug in payload.sources:
        try:
            run = _scraping_service.start(db, source_slug, payload.period_mode, start_date, end_date, admin.id)
        except RunAlreadyActiveError:
            results.append(
                ScrapingStartResult(
                    source=source_slug,
                    error="Un scraping est deja en cours pour cette source.",
                )
            )
        else:
            results.append(ScrapingStartResult(source=source_slug, run_id=run.id, status=run.status))

    return ScrapingStartResponse(results=results)


@router.get("/runs", response_model=PaginatedScrapingRuns, summary="Historique des executions de scraping")
def list_runs(
    page: int = Query(1, ge=1),
    page_size: int = Query(PAGE_SIZE_DEFAULT, ge=1, le=PAGE_SIZE_MAX),
    source: Optional[str] = Query(None),
    db: Database = Depends(get_db),
    _admin: User = Depends(get_current_admin),
) -> PaginatedScrapingRuns:
    runs, total = repository.list_runs(db, page, page_size, source)
    return PaginatedScrapingRuns(
        items=[ScrapingRunRead.model_validate(run) for run in runs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/runs/{run_id}", response_model=ScrapingRunRead, summary="Detail d'une execution (pour le polling)")
def get_run(
    run_id: int, db: Database = Depends(get_db), _admin: User = Depends(get_current_admin)
) -> ScrapingRunRead:
    run = repository.get_run(db, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution de scraping introuvable.")
    return ScrapingRunRead.model_validate(run)


@router.get("/notifications", response_model=PaginatedAdminNotifications, summary="Notifications administrateur")
def list_scraping_notifications(
    page: int = Query(1, ge=1),
    page_size: int = Query(PAGE_SIZE_DEFAULT, ge=1, le=PAGE_SIZE_MAX),
    unread_only: bool = Query(False),
    db: Database = Depends(get_db),
    _admin: User = Depends(get_current_admin),
) -> PaginatedAdminNotifications:
    items, total = notifications.list_notifications(db, page, page_size, unread_only)
    return PaginatedAdminNotifications(
        items=[AdminNotificationRead.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        unread_count=notifications.unread_count(db),
    )


@router.patch(
    "/notifications/{notification_id}",
    response_model=AdminNotificationRead,
    summary="Marquer une notification comme lue",
)
def mark_notification_read(
    notification_id: int, db: Database = Depends(get_db), _admin: User = Depends(get_current_admin)
) -> AdminNotificationRead:
    notification = notifications.mark_read(db, notification_id)
    if notification is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification introuvable.")
    return AdminNotificationRead.model_validate(notification)
