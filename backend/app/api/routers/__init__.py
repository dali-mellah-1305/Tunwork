"""Routeurs de l'API."""

from app.api.routers.admin import router as admin_router
from app.api.routers.admin_ai_usage import router as admin_ai_usage_router
from app.api.routers.admin_jobs import router as admin_jobs_router
from app.api.routers.admin_ocr import router as admin_ocr_router
from app.api.routers.admin_scraping import router as admin_scraping_router
from app.api.routers.ai import router as ai_router
from app.api.routers.auth import router as auth_router
from app.api.routers.oauth import router as oauth_router
from app.api.routers.cover_letters import router as cover_letters_router
from app.api.routers.cv import router as cv_router
from app.api.routers.cv_import import router as cv_import_router
from app.api.routers.cv_improve import router as cv_improve_router
from app.api.routers.cv_sections import router as cv_sections_router
from app.api.routers.cv_templates import router as cv_templates_router
from app.api.routers.cv_versions import router as cv_versions_router
from app.api.routers.jobs import router as jobs_router

__all__ = [
    "auth_router",
    "oauth_router",
    "cv_router",
    "cv_sections_router",
    "cv_templates_router",
    "cv_versions_router",
    "cv_improve_router",
    "ai_router",
    "cover_letters_router",
    "cv_import_router",
    "admin_router",
    "admin_ai_usage_router",
    "admin_ocr_router",
    "admin_scraping_router",
    "admin_jobs_router",
    "jobs_router",
]
