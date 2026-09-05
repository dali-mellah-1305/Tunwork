"""Schemas de l'espace administrateur."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.schemas.user import PASSWORD_MIN_LENGTH, UserRead, validate_password_strength

PAGE_SIZE_MAX = 100


class AdminDashboardStats(BaseModel):
    """Chiffres de synthese affiches sur le dashboard admin."""

    total_users: int
    total_admins: int


class RegistrationPoint(BaseModel):
    """Nombre d'inscriptions pour une journee donnee (`date` au format ISO YYYY-MM-DD)."""

    date: str
    count: int


class RegistrationsSeries(BaseModel):
    """Serie temporelle des inscriptions, pour la courbe du dashboard admin."""

    days: int
    points: List[RegistrationPoint]


class PaginatedUsers(BaseModel):
    """Page de resultats pour la liste des utilisateurs (calculee cote MongoDB)."""

    items: List[UserRead]
    total: int
    page: int
    page_size: int


class AdminProfileUpdate(BaseModel):
    """Mise a jour du profil de l'administrateur connecte.

    Le changement de mot de passe est optionnel : `current_password` n'est
    requis que si `new_password` est fourni.
    """

    full_name: Optional[str] = Field(None, min_length=2, max_length=120)
    email: Optional[EmailStr] = None
    current_password: Optional[str] = Field(None, min_length=1)
    new_password: Optional[str] = Field(None, min_length=PASSWORD_MIN_LENGTH, max_length=128)

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: Optional[str]) -> Optional[str]:
        return value.strip().lower() if value else value

    @field_validator("full_name")
    @classmethod
    def _normalize_full_name(cls, value: Optional[str]) -> Optional[str]:
        return " ".join(value.split()) if value else value

    @field_validator("new_password")
    @classmethod
    def _validate_new_password(cls, value: Optional[str]) -> Optional[str]:
        return validate_password_strength(value) if value else value

    @model_validator(mode="after")
    def _current_password_required_for_change(self) -> "AdminProfileUpdate":
        if self.new_password and not self.current_password:
            raise ValueError("Le mot de passe actuel est requis pour le modifier.")
        return self


# "partial_success" ajoute depuis l'implementation du moteur de scraping
# (plan_scraping.md) : extension additive du contrat existant (les 4 valeurs
# d'origine restent valides), pas un changement de forme.
ScrapingStatusValue = Literal["idle", "running", "success", "partial_success", "failed"]


class ScrapingStatus(BaseModel):
    """Etat du module de web scraping des offres d'emploi.

    `configured=False` distingue explicitement « module pas encore branche »
    de « zero offre recuperee ». Voir plan_admin.md (contrat d'origine) et
    plan_scraping.md (le moteur reel remplit desormais ces champs a partir du
    dernier `ScrapingRun`, voir app/api/routers/admin.py::get_scraping_status).
    """

    configured: bool = False
    status: ScrapingStatusValue = "idle"
    last_run_at: Optional[datetime] = None
    next_run_at: Optional[datetime] = None
    last_duration_seconds: Optional[float] = None
    jobs_fetched: Optional[int] = None
    new_jobs: Optional[int] = None
    error_count: Optional[int] = None
    sources: List[str] = Field(default_factory=list)
    recent_logs: List[str] = Field(default_factory=list)
