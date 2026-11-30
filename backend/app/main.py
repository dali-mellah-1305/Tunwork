"""Point d'entree de l'API TunWork (FastAPI).

Lancement en developpement :
    uvicorn app.main:app --reload --port 8000
"""

import logging
from contextlib import asynccontextmanager
from typing import Any, Dict

from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.body_limit import ImportBodyLimitMiddleware
from app.api.routers import (
    admin_ai_usage_router,
    admin_ocr_router,
    admin_jobs_router,
    admin_router,
    admin_scraping_router,
    ai_router,
    auth_router,
    cover_letters_router,
    oauth_router,
    cv_import_router,
    cv_improve_router,
    cv_router,
    cv_sections_router,
    cv_templates_router,
    cv_versions_router,
    jobs_router,
)
from app.core.config import settings
from app.core.billing_logging import BillingLogFilter
from app.database import mongo
from app.services import cv_import_jobs, cv_photo_extraction, ocr_service
from app.services.ai import client as ai_client
from app.services.scraping import repository as scraping_repository
from app.api.routers.cv_workspace import router as cv_workspace_router
from app.api.routers.cavi_api import router as cavi_api_router
from app.api.routers.billing import router as billing_router
from app.api.routers.admin_billing import router as admin_billing_router

def _configure_logging() -> None:
    """Installe un handler dedie sur le logger applicatif "tunwork".

    Sans cela, aucune configuration n'existe : le logger racine reste au niveau
    WARNING par defaut et tous les `logger.info(...)` de l'application sont
    silencieusement jetes — ce qui rend l'instrumentation (etapes et durees de
    l'import de CV, bascules du service IA) invisible au moment ou l'on en a
    justement besoin pour diagnostiquer.

    Le handler est pose sur "tunwork" et non sur la racine, avec `propagate`
    desactive, afin que les bibliotheques HTTP/IA ne modifient ni le format ni
    le niveau des traces applicatives. Le moteur OCR (PaddleOCR) vit dans un
    autre processus.
    """
    app_logger = logging.getLogger("tunwork")
    app_logger.setLevel(logging.INFO)
    app_logger.propagate = False
    if not app_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
                datefmt="%H:%M:%S",
            )
        )
        app_logger.addHandler(handler)
    for handler in app_logger.handlers:
        if not any(isinstance(item, BillingLogFilter) for item in handler.filters):
            handler.addFilter(BillingLogFilter())
    access_logger = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, BillingLogFilter) for item in access_logger.filters):
        access_logger.addFilter(BillingLogFilter())


_configure_logging()
logger = logging.getLogger("tunwork")


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    """Ouvre la connexion MongoDB au demarrage, libere les ressources partagees a l'arret.

    En environnement de test, `get_db` est remplace par une base en memoire
    (voir `tests/conftest.py`) : se connecter ici a une vraie instance
    MongoDB serait a la fois inutile et casserait l'independance des tests
    vis-a-vis d'une base reelle.
    """

    if not settings.is_test:
        mongo.connect()
        # Un run de scraping reste "running" en base uniquement si le process a
        # ete tue en plein scraping : sans ce nettoyage, le verrou anti-
        # concurrence par source (index partiel unique) resterait bloque
        # indefiniment apres un redemarrage (voir plan_scraping.md section 8).
        orphaned = scraping_repository.reset_orphaned_running_runs(mongo.get_database())
        if orphaned:
            logger.warning("scraping.orphaned_runs_reset count=%d", orphaned)
        ai_client.warm_up()
        cv_photo_extraction.warm_up()
    try:
        yield
    finally:
        cv_import_jobs.shutdown()
        ocr_service.close_client()
        if not settings.is_test:
            mongo.close()


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    description="API d'authentification de la WebApp TunWork.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    lifespan=_lifespan,
)

# Le frontend Next.js appelle l'API via son proxy (meme origine). CORS reste
# configure pour les appels directs (outils, tests, environnements separes).
# Ajoute AVANT CORS (donc a l'interieur) : la 413 d'un import trop gros garde
# ses en-tetes CORS. Voir api/body_limit.py.
app.add_middleware(ImportBodyLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Normalise les erreurs de validation en `{message, errors}`.

    `errors` associe chaque champ a son message, ce qui permet a l'interface
    de les afficher directement sous le bon input.
    """
    field_errors: Dict[str, str] = {}
    for error in exc.errors():
        location = [str(part) for part in error.get("loc", []) if part not in ("body", "query", "path")]
        field = ".".join(location) or "_"
        message = str(error.get("msg", "Valeur invalide."))
        # Pydantic prefixe les ValueError personnalisees.
        for prefix in ("Value error, ", "Assertion failed, "):
            if message.startswith(prefix):
                message = message[len(prefix) :]
        field_errors.setdefault(field, message)

    first_message = next(iter(field_errors.values()), "Les donnees envoyees sont invalides.")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"message": first_message, "errors": field_errors},
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Uniformise les erreurs HTTP au format `{message}` attendu par l'interface."""
    detail: Any = exc.detail
    content = detail if isinstance(detail, dict) else {"message": str(detail)}
    return JSONResponse(status_code=exc.status_code, content=content, headers=exc.headers)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Empeche toute fuite de detail technique vers le client."""
    logger.exception("Erreur non geree sur %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"message": "Une erreur interne est survenue. Merci de reessayer."},
    )


@app.get("/api/health", tags=["health"], summary="Verifier l'etat de l'API")
def health() -> Dict[str, str]:
    """Sonde de sante utilisee par le frontend et l'outillage."""
    return {"status": "ok", "environment": settings.ENVIRONMENT}


app.include_router(auth_router, prefix=settings.API_PREFIX)
app.include_router(oauth_router, prefix=settings.API_PREFIX)
app.include_router(cv_router, prefix=settings.API_PREFIX)
app.include_router(cv_workspace_router, prefix=settings.API_PREFIX)
app.include_router(cavi_api_router, prefix=settings.API_PREFIX)
app.include_router(cv_sections_router, prefix=settings.API_PREFIX)
app.include_router(cv_templates_router, prefix=settings.API_PREFIX)
app.include_router(cv_versions_router, prefix=settings.API_PREFIX)
app.include_router(cv_improve_router, prefix=settings.API_PREFIX)
app.include_router(ai_router, prefix=settings.API_PREFIX)
app.include_router(cover_letters_router, prefix=settings.API_PREFIX)
app.include_router(cv_import_router, prefix=settings.API_PREFIX)
app.include_router(admin_router, prefix=settings.API_PREFIX)
app.include_router(admin_ai_usage_router, prefix=settings.API_PREFIX)
app.include_router(admin_ocr_router, prefix=settings.API_PREFIX)
app.include_router(admin_scraping_router, prefix=settings.API_PREFIX)
app.include_router(admin_jobs_router, prefix=settings.API_PREFIX)
app.include_router(jobs_router, prefix=settings.API_PREFIX)
app.include_router(billing_router, prefix=settings.API_PREFIX)
app.include_router(admin_billing_router, prefix=settings.API_PREFIX)

# Fichiers uploades (photos de profil) : servis sous le meme prefixe /api afin
# de rester derriere le proxy same-origin de Next.js sans configuration dediee.
_uploads_dir = Path(settings.UPLOAD_DIR)
_uploads_dir.mkdir(parents=True, exist_ok=True)
app.mount("/api/uploads", StaticFiles(directory=str(_uploads_dir)), name="uploads")
