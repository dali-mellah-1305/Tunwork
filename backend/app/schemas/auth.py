"""Schemas lies a l'authentification."""

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.schemas.user import UserRead, validate_password_strength


class LoginRequest(BaseModel):
    """Charge utile de connexion."""

    email: EmailStr
    password: str = Field(..., min_length=1)

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class AuthResponse(BaseModel):
    """Reponse renvoyee apres une authentification reussie.

    Le JWT est egalement pose dans un cookie httpOnly ; il est expose ici pour
    les clients non navigateur (tests, scripts, futur client mobile).
    """

    user: UserRead
    access_token: str
    token_type: str = "bearer"


class MessageResponse(BaseModel):
    """Reponse generique porteuse d'un message affichable par l'interface."""

    message: str


class ForgotPasswordRequest(BaseModel):
    """Charge utile de reinitialisation directe du mot de passe.

    Pas de verification par email : l'utilisateur fournit son adresse et son
    nouveau mot de passe en un seul formulaire (aucune infrastructure d'envoi
    d'email n'existe encore dans ce projet).
    """

    email: EmailStr
    new_password: str = Field(..., description="Nouveau mot de passe en clair")
    new_password_confirm: str = Field(..., description="Confirmation du nouveau mot de passe")

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("new_password")
    @classmethod
    def _validate_password(cls, value: str) -> str:
        return validate_password_strength(value)

    @model_validator(mode="after")
    def _passwords_match(self) -> "ForgotPasswordRequest":
        if self.new_password != self.new_password_confirm:
            raise ValueError("Les mots de passe ne correspondent pas.")
        return self
