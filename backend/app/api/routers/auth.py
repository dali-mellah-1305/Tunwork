"""Routes d'authentification : inscription, connexion, session, deconnexion."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import create_access_token
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import AuthResponse, LoginRequest, MessageResponse
from app.schemas.user import UserCreate, UserRead
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_auth_cookie(response: Response, token: str) -> None:
    """Depose le JWT dans un cookie httpOnly (inaccessible au JavaScript)."""
    response.set_cookie(
        key=settings.AUTH_COOKIE_NAME,
        value=token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        path="/",
    )


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Creer un compte",
)
def register(payload: UserCreate, db: Session = Depends(get_db)) -> User:
    """Cree un compte utilisateur.

    Le mot de passe est hache avec bcrypt avant enregistrement. L'utilisateur
    n'est pas connecte automatiquement : il est redirige vers la page de
    connexion par l'interface.
    """
    try:
        user = auth_service.create_user(db, payload)
    except auth_service.EmailAlreadyRegisteredError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cette adresse email est deja utilisee.",
        )
    return user


@router.post("/login", response_model=AuthResponse, summary="Se connecter")
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)) -> AuthResponse:
    """Verifie les identifiants et ouvre une session authentifiee."""
    try:
        user = auth_service.authenticate_user(db, payload.email, payload.password)
    except auth_service.InvalidCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect.",
        )
    except auth_service.InactiveUserError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ce compte a ete desactive.",
        )

    token = create_access_token(subject=str(user.id))
    _set_auth_cookie(response, token)
    return AuthResponse(user=UserRead.model_validate(user), access_token=token)


@router.get("/me", response_model=UserRead, summary="Utilisateur connecte")
def read_current_user(current_user: User = Depends(get_current_user)) -> User:
    """Retourne le profil de l'utilisateur authentifie."""
    return current_user


@router.post("/logout", response_model=MessageResponse, summary="Se deconnecter")
def logout(response: Response) -> MessageResponse:
    """Invalide la session en supprimant le cookie d'authentification."""
    response.delete_cookie(
        key=settings.AUTH_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE,
    )
    return MessageResponse(message="Vous avez ete deconnecte.")
