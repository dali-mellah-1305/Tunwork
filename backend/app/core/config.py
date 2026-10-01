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

    # Flouci v2: use TEST APP keys for test payments, production app keys for live.
    FLOUCI_PUBLIC_KEY: str = ""
    FLOUCI_PRIVATE_KEY: str = ""
    FLOUCI_ACCEPT_CARD: bool = True
    BILLING_PUBLIC_URL: str = "http://localhost:3000"
    BILLING_API_PUBLIC_URL: str = "http://localhost:3000"

    # --- Base de donnees (MongoDB) ---
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "tunwork"

    # --- JWT ---
    JWT_SECRET_KEY: str = DEFAULT_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 jours

    # --- Cookie httpOnly transportant le JWT ---
    AUTH_COOKIE_NAME: str = "tunwork_access_token"
    AUTH_COOKIE_SECURE: bool = False  # True obligatoire en production (HTTPS)
    AUTH_COOKIE_SAMESITE: str = "lax"

    # OAuth callbacks passent par le proxy Next.js, sur le même hôte que le navigateur.
    OAUTH_APP_URL: str = "http://localhost:3000"
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_CALLBACK_URL: str = "http://localhost:3000/api/auth/oauth/google/callback"
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""
    GITHUB_CALLBACK_URL: str = "http://localhost:3000/api/auth/oauth/github/callback"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    SMTP_STARTTLS: bool = True

    # --- Quota de generations IA (3_Essaies.md) ---
    # 3 generations / 24h glissantes, controlees par profil ET par appareil.
    AI_GENERATION_QUOTA_MAX: int = 3
    AI_GENERATION_QUOTA_WINDOW_HOURS: int = 24
    # Cookie httpOnly identifiant l'appareil (PAS une adresse MAC : voir
    # 3_Essaies.md section B - le navigateur/le proxy Next.js ne permettent
    # pas d'obtenir une vraie adresse materielle). ~400 jours, comme le cookie
    # d'auth il est pose sur path="/" avec les memes SECURE/SAMESITE.
    DEVICE_COOKIE_NAME: str = "tunwork_device_id"
    DEVICE_COOKIE_MAX_AGE_SECONDS: int = 34_560_000
    # HMAC-SHA256 applique a l'identifiant d'appareil avant stockage (jamais
    # l'UUID en clair en base). Vide par defaut : repli sur JWT_SECRET_KEY,
    # deja un secret stable et deja obligatoire en production.
    DEVICE_ID_HMAC_SECRET: str = ""

    # --- Creation de comptes (le quota IA se contournerait en changeant d'email) ---
    # Nombre max d'inscriptions par appareil (cookie) et par IP sur la fenetre.
    # 0 desactive la limite concernee. La limite par IP est DESACTIVEE par
    # defaut : derriere le proxy Next.js, l'IP vue par le backend est celle
    # d'un en-tete X-Forwarded-For que le client peut forger (verifie : une IP
    # forgee est crue de bout en bout). Ne l'activer que si un reverse proxy de
    # confiance ECRASE cet en-tete et que uvicorn est regle en consequence
    # (--forwarded-allow-ips). Les IP loopback ne sont jamais comptees.
    SIGNUP_MAX_PER_DEVICE: int = 3
    SIGNUP_MAX_PER_IP: int = 0
    SIGNUP_WINDOW_HOURS: int = 24

    # --- CORS ---
    CORS_ORIGINS: str = "http://localhost:3000"

    # --- Export de CV (PDF/PNG/JPEG) ---
    # URL a laquelle le backend joint le frontend Next.js pour y faire
    # charger la page d'impression /cv/{id}/print par un navigateur headless
    # (voir services/cv_export_service.py). Distincte de CORS_ORIGINS (sens
    # inverse : c'est le backend qui appelle le frontend ici, pas l'inverse).
    FRONTEND_BASE_URL: str = "http://127.0.0.1:3000"
    CV_EXPORT_NAVIGATION_TIMEOUT_MS: int = 20000

    # --- IA primaire : GLM-5.3-Flash via Baseten (API compatible OpenAI) ---
    BASETEN_API_KEY: str = ""
    BASETEN_BASE_URL: str = "https://inference.baseten.co/v1"
    BASETEN_MODEL: str = "zai-org/GLM-5.3-Flash"
    # Le SDK OpenAI applique ce retry court avant que le service ne bascule
    # vers GLM-5.2. Le client NVIDIA reste sans retry pour eviter deux couches
    # de reprise successives.
    BASETEN_MAX_RETRIES: int = 1

    # --- IA de secours : Nemotron via NVIDIA (endpoint compatible OpenAI) ---
    AI_API_KEY: str = ""
    AI_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    # `z-ai/glm-5.2` a atteint sa fin de vie le 2026-08-21 (l'endpoint NVIDIA
    # repond 410 Gone) et `minimaxai/minimax-m3` renvoie un 429 immediat sur ce
    # compte. Modele retenu apres mesure sur le catalogue reellement servi par
    # la cle : reponse JSON exploitable en 4-7 s, la ou gpt-oss-20b demande 30 s
    # et ou gemma-4/mistral-nemotron/deepseek-v4-pro expirent a 50 s.
    AI_MODEL: str = "nvidia/nemotron-3-super-120b-a12b"
    # Anciens replis conserves dans la configuration pour compatibilite avec
    # les deploiements existants, mais ils ne font plus partie de la chaine
    # active (voir `_build_attempt_chain`, qui ne lit que `AI_MODEL`) :
    # Baseten/GLM-5.3-Flash -> NVIDIA/AI_MODEL -> Gemini -> OpenRouter.
    # Mesures 2026-09-04 : deepseek-v4-flash expire a 90 s et mistral-large-2
    # renvoie 404 sur ce compte - ne pas les remettre dans la chaine sans les
    # reverifier.
    AI_FALLBACK_MODEL: str = "deepseek-ai/deepseek-v4-flash-0731"
    AI_FALLBACK_MODEL_2: str = "mistralai/mistral-large-2-instruct"
    AI_TIMEOUT_SECONDS: int = 90

    # --- IA de secours (3e palier) : Gemini via l'API OpenAI-compatible Google ---
    GEMINI_API_KEY: str = ""
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    # `gemini-3.7-flash` renvoie un 429 "exceeded your current quota" immediat et
    # persistant (quota gratuit nul sur ce modele) ; `gemini-3.6-flash` est celui
    # que Google designe explicitement dans ses messages d'erreur 404 pour les
    # anciens modeles, et il repond en ~32 s avec un JSON exploitable.
    GEMINI_MODEL: str = "gemini-3.6-flash"
    GEMINI_TIMEOUT_SECONDS: int = 90
    # Comme pour NVIDIA/OpenRouter (max_retries=0, cf. client.py), le SDK ne
    # doit pas relancer sa propre boucle de retry ici - sans quoi un appel qui
    # echoue double son temps d'attente (2 x GEMINI_TIMEOUT_SECONDS), depassant
    # le timeout cote client (AI_TIMEOUT_MS) alors meme que le backend continue
    # de travailler. Observe en pratique : latence de 175-181s pour un budget
    # de 90s configure.
    GEMINI_MAX_RETRIES: int = 0

    # --- IA de dernier recours (4e palier) : OpenRouter ---
    # Dernier maillon de la chaine Baseten -> NVIDIA -> Gemini -> OpenRouter
    # (voir _build_attempt_chain). Un palier sans cle/modele est simplement
    # omis de la chaine.
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    # `minimax/minimax-m3:free` verifie via GET /v1/models + un appel de test
    # sur ce compte le 2026-09-07 : reponse propre (pas de preambule ni de
    # bruit de raisonnement contrairement aux modeles "reasoning" du meme
    # catalogue), ~1.2s pour un accuse, JSON valide sur un prompt d'extraction.
    # `google/gemma-4-31b-it:free` teste au meme moment et ecarte : 429
    # rate-limited immediat sur le pool gratuit partage. Ne pas renseigner un
    # identifiant sans le verifier au prealable via /v1/models.
    OPENROUTER_MODEL: str = "minimax/minimax-m3:free"
    AI_OPENROUTER_TIMEOUT_SECONDS: int = 90

    # --- OCR PaddleOCR (runtime HTTP separe, voir ocr-runtime/) ---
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

    # --- Seed du premier administrateur (voir scripts/seed_admin.py) ---
    # Valeurs de developpement demandees, surchargeables en production.
    ADMIN_EMAIL: str = "admin@gmail.com"
    ADMIN_PASSWORD: str = "admin123"

    # --- Scraping d'offres d'emploi (voir app/services/scraping/) ---
    SCRAPING_ENABLED: bool = True
    SCRAPING_USER_AGENT: str = "TunWorkBot/1.0 (+contact@exemple.tn)"
    SCRAPING_REQUEST_TIMEOUT_SECONDS: float = 20.0
    SCRAPING_MAX_RETRIES: int = 3
    # Delai entre deux requetes vers une meme source (politesse, evite de
    # surcharger le site source - voir scraping/http.py).
    SCRAPING_DELAY_SECONDS: float = 1.5
    SCRAPING_MAX_CONCURRENCY: int = 2
    # Garde-fou dur : nombre max de pages de listing parcourues par run, quelle
    # que soit la periode demandee.
    SCRAPING_MAX_PAGES: int = 30
    # Repli navigateur (Playwright, deja installe pour l'export CV) pour les
    # sources dont l'acces HTTP simple est bloque. Desactive par defaut : cout
    # memoire non negligeable sur cette machine, et n'aide que dans certains
    # cas de challenge anti-bot "managed" (voir plan_scraping.md section 4).
    SCRAPING_BROWSER_FETCH_ENABLED: bool = False

    @property
    def ai_is_configured(self) -> bool:
        return bool(self.AI_API_KEY.strip())

    @property
    def baseten_is_configured(self) -> bool:
        return bool(self.BASETEN_API_KEY.strip() and self.BASETEN_MODEL.strip())

    @property
    def gemini_is_configured(self) -> bool:
        return bool(self.GEMINI_API_KEY.strip() and self.GEMINI_MODEL.strip())

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() in {"production", "prod"}

    @property
    def is_test(self) -> bool:
        return self.ENVIRONMENT.lower() == "test"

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
