"""Logique metier de l'authentification.

Les routes restent fines : toute la logique (unicite de l'email, hachage,
verification des identifiants) est centralisee ici.
"""

from typing import Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.user import User
from app.schemas.user import UserCreate


class AuthError(Exception):
    """Erreur metier d'authentification."""


class EmailAlreadyRegisteredError(AuthError):
    """L'adresse email est deja associee a un compte."""


class InvalidCredentialsError(AuthError):
    """Email inconnu ou mot de passe incorrect."""


class InactiveUserError(AuthError):
    """Le compte existe mais a ete desactive."""


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """Recherche un utilisateur par email (insensible a la casse)."""
    normalized = email.strip().lower()
    return db.execute(select(User).where(User.email == normalized)).scalar_one_or_none()


def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
    """Recherche un utilisateur par identifiant."""
    return db.get(User, user_id)


def create_user(db: Session, payload: UserCreate) -> User:
    """Cree un compte utilisateur.

    Leve `EmailAlreadyRegisteredError` si l'email est deja utilise.
    """
    if get_user_by_email(db, payload.email) is not None:
        raise EmailAlreadyRegisteredError(payload.email)

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        # Filet de securite : deux inscriptions simultanees avec le meme email.
        # La contrainte UNIQUE en base reste la source de verite.
        db.rollback()
        raise EmailAlreadyRegisteredError(payload.email) from exc

    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Verifie les identifiants et retourne l'utilisateur correspondant.

    Leve `InvalidCredentialsError` si l'email est inconnu ou le mot de passe
    incorrect (message identique dans les deux cas pour ne pas reveler
    l'existence d'un compte), `InactiveUserError` si le compte est desactive.
    """
    user = get_user_by_email(db, email)
    if user is None:
        # On effectue malgre tout une verification bcrypt sur un hash factice
        # afin d'uniformiser le temps de reponse (protection contre l'enumeration
        # d'adresses email par mesure du temps).
        verify_password(password, "$2b$12$" + "0" * 53)
        raise InvalidCredentialsError(email)

    if not verify_password(password, user.password_hash):
        raise InvalidCredentialsError(email)

    if not user.is_active:
        raise InactiveUserError(email)

    return user
