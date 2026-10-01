"""Logique metier de l'authentification.

Les routes restent fines : toute la logique (unicite de l'email, hachage,
verification des identifiants) est centralisee ici.
"""

from datetime import datetime, timezone
from typing import Optional

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.security import hash_password, verify_password
from app.models_mongo.counters import next_id
from app.models_mongo.user import User
from app.schemas.user import UserCreate


class AuthError(Exception):
    """Erreur metier d'authentification."""


class EmailAlreadyRegisteredError(AuthError):
    """L'adresse email est deja associee a un compte."""


class InvalidCredentialsError(AuthError):
    """Email inconnu ou mot de passe incorrect."""


class InactiveUserError(AuthError):
    """Le compte existe mais a ete desactive."""


class UserNotFoundError(AuthError):
    """Aucun compte n'est associe a cette adresse email."""


def get_user_by_email(db: Database, email: str) -> Optional[User]:
    """Recherche un utilisateur par email (insensible a la casse)."""
    normalized = email.strip().lower()
    document = db.users.find_one({"email": normalized})
    return User.from_document(document) if document else None


def get_user_by_id(db: Database, user_id: int) -> Optional[User]:
    """Recherche un utilisateur par identifiant."""
    document = db.users.find_one({"_id": user_id})
    return User.from_document(document) if document else None


def create_user(db: Database, payload: UserCreate) -> User:
    """Cree un compte utilisateur.

    Leve `EmailAlreadyRegisteredError` si l'email est deja utilise.
    """
    normalized_email = payload.email.strip().lower()
    if get_user_by_email(db, normalized_email) is not None:
        raise EmailAlreadyRegisteredError(payload.email)

    now = datetime.now(timezone.utc)
    document = {
        "_id": next_id(db, "users"),
        "full_name": payload.full_name,
        "profile_type": payload.profile_type,
        "email": normalized_email,
        "password_hash": hash_password(payload.password),
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    try:
        db.users.insert_one(document)
    except DuplicateKeyError as exc:
        # Filet de securite : deux inscriptions simultanees avec le meme email.
        # L'index unique sur `email` reste la source de verite.
        raise EmailAlreadyRegisteredError(payload.email) from exc

    return User.from_document(document)


def authenticate_user(db: Database, email: str, password: str) -> User:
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


def reset_password(db: Database, email: str, new_password: str) -> User:
    """Modifie le mot de passe après vérification du code email par la route.

    Ce service interne ne doit jamais être exposé sans preuve d'identité.
    Leve `UserNotFoundError` si l'email est inconnu.
    """
    user = get_user_by_email(db, email)
    if user is None:
        raise UserNotFoundError(email)

    now = datetime.now(timezone.utc)
    new_hash = hash_password(new_password)
    db.users.update_one(
        {"_id": user.id},
        {"$set": {"password_hash": new_hash, "updated_at": now}},
    )
    user.password_hash = new_hash
    user.updated_at = now
    return user
