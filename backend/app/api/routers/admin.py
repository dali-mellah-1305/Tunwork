"""Routes de l'espace administrateur.

Toutes les routes exigent `get_current_admin` : un utilisateur authentifie
mais non-admin recoit 403, un utilisateur non authentifie recoit 401 (leve
par `get_current_user`, dont `get_current_admin` depend).
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.database import Database

from app.api.deps import get_current_admin
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.admin import (
    AdminDashboardStats,
    AdminProfileUpdate,
    PaginatedUsers,
    RegistrationsSeries,
    ScrapingStatus,
)
from app.schemas.user import UserRead
from app.services import admin_service, auth_service
from app.services.scraping import repository as scraping_repository
from app.services.scraping.sources import SOURCE_REGISTRY

router = APIRouter(prefix="/admin", tags=["admin"])

PAGE_SIZE_DEFAULT = 20
PAGE_SIZE_MAX = 100


@router.get("/dashboard", response_model=AdminDashboardStats, summary="Chiffres de synthese")
def get_dashboard_stats(
    db: Database = Depends(get_db), _admin: User = Depends(get_current_admin)
) -> AdminDashboardStats:
    total_users, total_admins = admin_service.dashboard_stats(db)
    return AdminDashboardStats(total_users=total_users, total_admins=total_admins)


@router.get(
    "/dashboard/registrations",
    response_model=RegistrationsSeries,
    summary="Inscriptions par jour, pour la courbe du dashboard",
)
def get_registrations_series(
    days: int = Query(30, ge=1, le=365),
    db: Database = Depends(get_db),
    _admin: User = Depends(get_current_admin),
) -> RegistrationsSeries:
    points = admin_service.registrations_by_day(db, days)
    return RegistrationsSeries(days=days, points=points)


@router.get("/profile", response_model=UserRead, summary="Profil de l'administrateur connecte")
def get_admin_profile(admin: User = Depends(get_current_admin)) -> User:
    return admin


@router.patch("/profile", response_model=UserRead, summary="Modifier le profil de l'administrateur connecte")
def update_admin_profile(
    payload: AdminProfileUpdate,
    db: Database = Depends(get_db),
    admin: User = Depends(get_current_admin),
) -> User:
    try:
        return admin_service.update_admin_profile(db, admin, payload)
    except auth_service.EmailAlreadyRegisteredError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cette adresse email est deja utilisee.",
        )
    except admin_service.IncorrectCurrentPasswordError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Mot de passe actuel incorrect.",
        )


@router.get("/users", response_model=PaginatedUsers, summary="Lister les utilisateurs (pagine)")
def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(PAGE_SIZE_DEFAULT, ge=1, le=PAGE_SIZE_MAX),
    search: Optional[str] = Query(None, max_length=120),
    db: Database = Depends(get_db),
    _admin: User = Depends(get_current_admin),
) -> PaginatedUsers:
    users, total = admin_service.list_users(db, page, page_size, search)
    return PaginatedUsers(
        items=[UserRead.model_validate(user) for user in users],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/scraping/status", response_model=ScrapingStatus, summary="Etat du monitoring de web scraping")
def get_scraping_status(
    db: Database = Depends(get_db), _admin: User = Depends(get_current_admin)
) -> ScrapingStatus:
    """Agrege le dernier `ScrapingRun` (ou celui en cours) dans le contrat existant.

    Le contrat d'origine (plan_admin.md) est conserve a l'identique : seul son
    contenu change, desormais alimente par le moteur reel (plan_scraping.md)
    plutot que par des valeurs par defaut figees.
    """
    sources = list(SOURCE_REGISTRY.keys())
    active_run = scraping_repository.get_active_run(db)
    latest_run = active_run
    if latest_run is None:
        runs, _total = scraping_repository.list_runs(db, page=1, page_size=1)
        latest_run = runs[0] if runs else None

    if latest_run is None:
        return ScrapingStatus(configured=True, sources=sources)

    duration_seconds: Optional[float] = None
    if latest_run.finished_at is not None:
        duration_seconds = (latest_run.finished_at - latest_run.started_at).total_seconds()

    return ScrapingStatus(
        configured=True,
        status=latest_run.status,
        last_run_at=latest_run.started_at,
        last_duration_seconds=duration_seconds,
        jobs_fetched=latest_run.offers_found,
        new_jobs=latest_run.offers_created,
        error_count=latest_run.error_count,
        sources=sources,
        recent_logs=list(latest_run.errors_sample[-5:]),
    )
