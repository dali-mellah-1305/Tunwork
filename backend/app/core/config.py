"""Configuration de l'application, chargee depuis les variables d'environnement."""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_JWT_SECRET = "change-me-generate-a-random-secret"


class Settings(BaseSettings):
    """Parametres applicatifs.

    Toutes les valeurs sensibles proviennent de l'environnement (fichier .env
    en developpement). Aucun secret n'est ecrit en dur dans le code.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Application ---
    APP_NAME: str = "TunWork API"
    API_PREFIX: str = "/api"
    ENVIRONMENT: str = "development"

    # --- Base de donnees ---
    DATABASE_URL: str = "postgresql+psycopg://tunwork:tunwork_password@localhost:5432/tunwork"

    # --- JWT ---
    JWT_SECRET_KEY: str = DEFAULT_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 jours

    # --- Cookie httpOnly transportant le JWT ---
    AUTH_COOKIE_NAME: str = "tunwork_access_token"
    AUTH_COOKIE_SECURE: bool = False  # True obligatoire en production (HTTPS)
    AUTH_COOKIE_SAMESITE: str = "lax"

    # --- CORS ---
    CORS_ORIGINS: str = "http://localhost:3000"

    # --- IA (endpoint compatible OpenAI, ici heberge par NVIDIA) ---
    AI_API_KEY: str = ""
    AI_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    AI_MODEL: str = "z-ai/glm-5.2"
    # Bascule automatique (une seule tentative) quand le modele principal est
    # limite en debit, en erreur serveur, ou injoignable - voir _complete()
    # dans services/ai/service.py. Verifie via GET /v1/models le 2026-08-15 :
    # ne pas modifier cet identifiant sans reverifier qu'il existe toujours.
    AI_FALLBACK_MODEL: str = "deepseek-ai/deepseek-v4-flash-0731"
    AI_TIMEOUT_SECONDS: int = 90

    # --- OCR EasyOCR (runtime HTTP separe, voir ocr-runtime/) ---
    OCR_SERVICE_URL: str = "http://127.0.0.1:8080"
    OCR_CONNECT_TIMEOUT_SECONDS: float = 5.0
    OCR_READ_TIMEOUT_SECONDS: float = 300.0
    OCR_MAX_CONCURRENCY: int = 1
    OCR_MAX_PAGES: int = 5
    # Redressement (deskew) applique par le runtime, PDF et images confondus.
    OCR_USE_DOC_ORIENTATION_CLASSIFY: bool = True

    # --- Fichiers (photo de profil, import de CV) ---
    MAX_IMPORT_FILE_SIZE_MB: int = 10
    MAX_PHOTO_SIZE_MB: int = 5
    UPLOAD_DIR: str = "uploads"

    # --- Offres d'emploi (recommandation) ---
    # Vide par defaut : resolu par job_matching.py relativement a ce fichier
    # (racine du depot / job_db/tunijobs_jobs.json), independamment du
    # repertoire de travail du processus. Permet de pointer vers un autre
    # fichier si besoin (tests, deploiement).
    JOB_DB_PATH: str = ""

    @property
    def ai_is_configured(self) -> bool:
        return bool(self.AI_API_KEY.strip())

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() in {"production", "prod"}

    @property
    def cors_origins(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Instance unique des parametres (mise en cache)."""
    settings = Settings()
    if settings.is_production and settings.JWT_SECRET_KEY == DEFAULT_JWT_SECRET:
        raise RuntimeError(
            "JWT_SECRET_KEY doit etre defini avec une valeur secrete en production."
        )
    return settings


settings = get_settings()
