"""Modele de domaine utilisateur (collection `users`)."""

from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict

USER_ROLE = "USER"
ADMIN_ROLE = "ADMIN"


class User(BaseModel):
    """Compte utilisateur de la WebApp.

    Le mot de passe n'est jamais stocke en clair : seule sa version hachee
    (bcrypt) est persistee dans `password_hash`.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    password_hash: str
    profile_type: str = "professional"
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    avatar_url: Optional[str] = None
    role: str = USER_ROLE
    is_active: bool = True
    created_at: datetime
    updated_at: datetime

    @property
    def is_admin(self) -> bool:
        return self.role == ADMIN_ROLE

    @classmethod
    def from_document(cls, document: Dict[str, Any]) -> "User":
        return cls(
            id=document["_id"],
            full_name=document["full_name"],
            email=document["email"],
            password_hash=document["password_hash"],
            profile_type=document.get("profile_type", "professional"),
            first_name=document.get("first_name"),
            last_name=document.get("last_name"),
            avatar_url=document.get("avatar_url"),
            # Absent sur tout compte cree avant l'introduction du role :
            # traite comme USER sans ecriture de backfill necessaire.
            role=document.get("role", USER_ROLE),
            is_active=document.get("is_active", True),
            created_at=document["created_at"],
            updated_at=document["updated_at"],
        )

    def to_document(self) -> Dict[str, Any]:
        return {
            "_id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "password_hash": self.password_hash,
            "profile_type": self.profile_type,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "avatar_url": self.avatar_url,
            "role": self.role,
            "is_active": self.is_active,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
