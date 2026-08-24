"""Routeurs de l'API."""

from app.api.routers.ai import router as ai_router
from app.api.routers.auth import router as auth_router
from app.api.routers.cv import router as cv_router
from app.api.routers.cv_import import router as cv_import_router
from app.api.routers.cv_sections import router as cv_sections_router

__all__ = ["auth_router", "cv_router", "cv_sections_router", "ai_router", "cv_import_router"]
