"""Dependances partagees par les routes."""

from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.user import User
from app.services import auth_service

CREDENTIALS_ERROR = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Vous n'etes pas connecte.",
    headers={"WWW-Authenticate": "Bearer"},
)


def _extract_token(request: Request) -> Optional[str]:
    """Recupere le JWT depuis le cookie httpOnly, sinon l'en-tete Authorization."""
    token = request.cookies.get(settings.AUTH_COOKIE_NAME)
    if token:
        return token

    authorization = request.headers.get("Authorization", "")
    scheme, _, param = authorization.partition(" ")
    if scheme.lower() == "bearer" and param:
        return param
    return None


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    """Retourne l'utilisateur authentifie ou leve une 401."""
    token = _extract_token(request)
    if not token:
        raise CREDENTIALS_ERROR

    subject = decode_access_token(token)
    if subject is None:
        raise CREDENTIALS_ERROR

    try:
        user_id = int(subject)
    except (TypeError, ValueError):
        raise CREDENTIALS_ERROR

    user = auth_service.get_user_by_id(db, user_id)
    if user is None:
        raise CREDENTIALS_ERROR
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ce compte a ete desactive.",
        )
    return user
