"""Routes d'authentification : inscription, connexion, session, deconnexion."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pymongo.database import Database

from app.api.deps import get_current_user
from app.api.device import get_device_hash
from app.core.config import settings
from app.core.security import create_access_token
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.admin import AdminProfileUpdate
from app.schemas.auth import AuthResponse, ForgotPasswordRequest, LoginRequest, MessageResponse
from app.schemas.user import UserCreate, UserRead
from app.services import admin_service, auth_service, signup_guard, email_verification
from pydantic import BaseModel, EmailStr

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
def register(
    payload: UserCreate,
    request: Request,
    db: Database = Depends(get_db),
    device_hash: str = Depends(get_device_hash),
) -> User:
    """Cree un compte utilisateur.

    Le mot de passe est hache avec bcrypt avant enregistrement. L'utilisateur
    n'est pas connecte automatiquement : il est redirige vers la page de
    connexion par l'interface. Le nombre de comptes crees par appareil et par
    IP est plafonne (voir `signup_guard`).
    """
    try:
        reservation = signup_guard.reserve(db, device_hash, request.client.host if request.client else None)
    except signup_guard.SignupLimitReachedError:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "message": "Trop de comptes ont ete crees depuis cet appareil ou ce reseau. Reessayez plus tard.",
                "reason": "SIGNUP_LIMIT_REACHED",
            },
        )
    try:
        user = auth_service.create_user(db, payload)
    except auth_service.EmailAlreadyRegisteredError:
        signup_guard.release(db, reservation)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cette adresse email est deja utilisee.",
        )
    except Exception:
        signup_guard.release(db, reservation)
        raise
    return user


@router.post("/login", response_model=AuthResponse, summary="Se connecter")
def login(payload: LoginRequest, response: Response, db: Database = Depends(get_db)) -> AuthResponse:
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


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    summary="Reinitialiser son mot de passe",
)
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Database = Depends(get_db),
                    device_hash: str = Depends(get_device_hash)) -> MessageResponse:
    """Vérifie le code email avant de modifier le mot de passe."""
    from app.api.routers.oauth import same_origin
    same_origin(request)
    email_verification.consume(db, str(payload.email), "reset", device_hash, payload.verification_code)
    try:
        auth_service.reset_password(db, payload.email, payload.new_password)
    except auth_service.UserNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aucun compte n'est associe a cette adresse email.",
        )
    return MessageResponse(message="Mot de passe reinitialise avec succes.")


class ResetEmailRequest(BaseModel):
    email: EmailStr


@router.post("/forgot-password/request", response_model=MessageResponse)
def request_password_reset(payload: ResetEmailRequest, request: Request,
                           db: Database = Depends(get_db), device_hash: str = Depends(get_device_hash)):
    from app.api.routers.oauth import same_origin
    same_origin(request)
    user = auth_service.get_user_by_email(db, str(payload.email))
    email_verification.issue(db, str(payload.email), "reset", device_hash, deliver=bool(user and user.is_active))
    return MessageResponse(message="Si ce compte existe, un code de vérification a été envoyé par email.")


@router.get("/me", response_model=UserRead, summary="Utilisateur connecte")
def read_current_user(current_user: User = Depends(get_current_user)) -> User:
    """Retourne le profil de l'utilisateur authentifie."""
    return current_user


@router.patch("/me", response_model=UserRead, summary="Modifier son propre profil")
def update_current_user(
    payload: AdminProfileUpdate,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> User:
    """Modifie le profil (nom, email, mot de passe) de l'utilisateur connecte.

    Reutilise `admin_service.update_admin_profile` : malgre son nom, cette
    logique (unicite de l'email, verification du mot de passe actuel avant
    changement, hachage) ne depend d'aucune regle propre au role admin - elle
    s'applique tel quel a n'importe quel compte (voir aussi
    `admin_router.py::update_admin_profile`, meme fonction pour l'espace admin).
    """
    try:
        return admin_service.update_admin_profile(db, current_user, payload)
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
