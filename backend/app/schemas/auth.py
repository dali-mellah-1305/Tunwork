"""Schemas lies a l'authentification."""

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.user import UserRead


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
