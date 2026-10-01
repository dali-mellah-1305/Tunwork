"""Schemas lies a l'utilisateur.

Ces regles de validation sont la reference : le frontend les duplique pour
l'experience utilisateur, mais le backend ne fait jamais confiance au client.
"""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128
FULL_NAME_MIN_LENGTH = 2
FULL_NAME_MAX_LENGTH = 120


def validate_password_strength(password: str) -> str:
    """Verifie la robustesse minimale d'un mot de passe."""
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(
            "Le mot de passe doit contenir au moins {0} caracteres.".format(PASSWORD_MIN_LENGTH)
        )
    if len(password) > PASSWORD_MAX_LENGTH:
        raise ValueError(
            "Le mot de passe ne doit pas depasser {0} caracteres.".format(PASSWORD_MAX_LENGTH)
        )
    if not any(char.isalpha() for char in password):
        raise ValueError("Le mot de passe doit contenir au moins une lettre.")
    if not any(char.isdigit() for char in password):
        raise ValueError("Le mot de passe doit contenir au moins un chiffre.")
    return password


class UserCreate(BaseModel):
    """Charge utile d'inscription."""

    full_name: str = Field(..., description="Nom complet de l'utilisateur")
    email: EmailStr = Field(..., description="Adresse email, unique")
    password: str = Field(..., description="Mot de passe en clair (jamais stocke tel quel)")
    password_confirm: str = Field(..., description="Confirmation du mot de passe")
    accept_terms: bool = Field(..., description="Acceptation des conditions d'utilisation")
    profile_type: Literal["professional", "student"] = "professional"

    @field_validator("full_name")
    @classmethod
    def _validate_full_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < FULL_NAME_MIN_LENGTH:
            raise ValueError(
                "Le nom doit contenir au moins {0} caracteres.".format(FULL_NAME_MIN_LENGTH)
            )
        if len(cleaned) > FULL_NAME_MAX_LENGTH:
            raise ValueError(
                "Le nom ne doit pas depasser {0} caracteres.".format(FULL_NAME_MAX_LENGTH)
            )
        return cleaned

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("password")
    @classmethod
    def _validate_password(cls, value: str) -> str:
        return validate_password_strength(value)

    @field_validator("accept_terms")
    @classmethod
    def _validate_terms(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Vous devez accepter les conditions d'utilisation.")
        return value

    @model_validator(mode="after")
    def _passwords_match(self) -> "UserCreate":
        if self.password != self.password_confirm:
            raise ValueError("Les mots de passe ne correspondent pas.")
        return self


class UserRead(BaseModel):
    """Representation publique d'un utilisateur.

    Ne contient jamais `password_hash` ni aucune donnee sensible.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    role: str
    profile_type: Literal["professional", "student"] = "professional"
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    avatar_url: Optional[str] = None
    is_active: bool
    created_at: datetime
