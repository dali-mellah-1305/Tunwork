"""Configuration de l'application, chargee depuis les variables d'environnement."""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_JWT_SECRET = "change-me-generate-a-random-secret"


def _unique_csv(values: List[str]) -> List[str]:
    result: List[str] = []
    for value in values:
        value = value.strip()
        if value and value not in result:
            result.append(value)
    return result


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
    # Debit maximal des appels IA "texte court" par utilisateur et par minute
    # (aucun essai de generation consomme). 0 desactive la limite.
    AI_TEXT_RATE_LIMIT_PER_MINUTE: int = 20
    # Lettres de motivation (services/cover_letter_*) : budget de sortie du modele,
    # effort de raisonnement (vide = defaut du fournisseur) et plafond de lettres
    # enregistrees par candidat (borne le stockage). 0 desactive le plafond.
    COVER_LETTER_MAX_TOKENS: int = 2048
    COVER_LETTER_REASONING_EFFORT: str = "low"
    COVER_LETTER_MAX_PER_USER: int = 100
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

    # --- IA : Gemini uniquement (fournisseur de Cavi), via l'API OpenAI-compatible Google ---
    GEMINI_API_KEY: str = ""
    # Pool de cles repris de Cavi (GEMINI_API_KEY_1..3), separees par des
    # virgules. Comme dans Cavi, chaque modele est essaye avec chaque cle avant
    # de passer au modele suivant : un 429/quota sur une cle bascule sur la
    # suivante. Combine a GEMINI_API_KEY (dedoublonne).
    GEMINI_API_KEYS: str = ""
    GEMINI_API_KEY_1: str = ""
    GEMINI_API_KEY_2: str = ""
    GEMINI_API_KEY_3: str = ""
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    # `gemini-3.7-flash` renvoie un 429 "exceeded your current quota" immediat et
    # persistant (quota gratuit nul sur ce modele) ; `gemini-3.6-flash` est celui
    # que Google designe explicitement dans ses messages d'erreur 404 pour les
    # anciens modeles, et il repond en ~32 s avec un JSON exploitable.
    GEMINI_MODEL: str = "gemini-3.6-flash"
    # Modeles Gemini de repli, separes par des virgules, essayes dans l'ordre
    # apres GEMINI_MODEL. Ordre de Cavi sans gemini-3.7-flash (429 ci-dessus) ;
    # les deux ont repondu 200 sur les cles du pool Cavi le 2026-10-02.
    GEMINI_FALLBACK_MODELS: str = "gemini-3.5-flash,gemini-flash-latest"
    GEMINI_TIMEOUT_SECONDS: int = 90
    # Apres une erreur serveur (5xx) ou une indisponibilite du MODELE, ce modele est ecarte pendant ce delai :
    # les appels suivants passent directement au modele de repli au lieu de reperdre le temps d'un echec
    # (observe : 503 apres 11 s, ou jusqu'a 36 s pour une requete triviale, a chaque import). 0 desactive.
    GEMINI_MODEL_COOLDOWN_SECONDS: int = 60
    # Budget total d'un appel IA, replis compris. Reste sous AI_TIMEOUT_MS du
    # frontend (200 s) : au-dela, le navigateur a abandonne et un nouveau palier
    # ne ferait que consommer des tokens pour rien.
    GEMINI_CHAIN_BUDGET_SECONDS: int = 170
    # Le SDK ne doit pas relancer sa propre boucle de retry ici - sans quoi un appel qui
    # echoue double son temps d'attente (2 x GEMINI_TIMEOUT_SECONDS), depassant
    # le timeout cote client (AI_TIMEOUT_MS) alors meme que le backend continue
    # de travailler. Observe en pratique : latence de 175-181s pour un budget
    # de 90s configure.
    GEMINI_MAX_RETRIES: int = 0
    # Effort de raisonnement du parsing de CV (reasoning_effort de l'API Gemini
    # compatible OpenAI ; vide = defaut du modele). Mesure : avec le defaut, les
    # tokens de reflexion s'imputent sur max_tokens et la reponse JSON d'un CV de
    # 2 pages etait tronquee (finish_reason=length) apres ~50 s ; "low" la rend
    # complete en quelques secondes.
    # "none" : mesure sur un CV de quelques lignes, "low" met 47 a 89 s (le modele "reflechit") contre 8 a 20 s avec
    # "none", pour une extraction equivalente ; au-dela de GEMINI_PARSE_TIMEOUT_SECONDS l'import echouait.
    GEMINI_PARSE_REASONING_EFFORT: str = "none"
    # Delai d'un appel de structuration de CV : sous GEMINI_TIMEOUT_SECONDS pour
    # qu'un modele bloque laisse le temps d'en essayer un autre dans le budget
    # de l'import (reponses reussies mesurees : 10 a 41 s).
    GEMINI_PARSE_TIMEOUT_SECONDS: int = 60

    # --- OCR par vision Gemini (voir services/vision_ocr.py) ---
    # Moteur principal des pages image : une page en ~5 s quel que soit le nombre
    # de lignes, contre 0,5 a 1 s PAR LIGNE pour PP-OCRv5 sur CPU (133 lignes =
    # 68 s). Le runtime local reste le repli si Gemini echoue ou est desactive.
    OCR_VISION_ENABLED: bool = True
    OCR_VISION_TIMEOUT_SECONDS: float = 30.0
    # Budget de la vision replis compris, pour laisser sa chance au moteur local.
    OCR_VISION_BUDGET_SECONDS: float = 45.0
    OCR_VISION_PAGE_WORKERS: int = 3

    # --- OCR PaddleOCR (runtime HTTP separe, voir ocr-runtime/) ---
    OCR_SERVICE_URL: str = "http://127.0.0.1:8080"
    OCR_CONNECT_TIMEOUT_SECONDS: float = 5.0
    # Delai de lecture adapte au nombre de pages : BASE + PER_PAGE * pages,
    # plafonne par OCR_READ_TIMEOUT_SECONDS. Une page = 300 s (comme avant) ;
    # 5 pages = 780 s, plafonne a 660 s. L'inference VL-1.5 sur CPU est lente
    # (~104 s mesures pour une page de test, voir ocr-runtime/README.md) : ce
    # budget doit rester inferieur aux delais du proxy et du client (frontend :
    # apiClient.ts / next.config.mjs), eux-memes > OCR max + budget IA.
    OCR_BASE_TIMEOUT_SECONDS: float = 180.0
    OCR_PER_PAGE_TIMEOUT_SECONDS: float = 120.0
    OCR_READ_TIMEOUT_SECONDS: float = 660.0
    # Secret partage envoye au runtime en `X-OCR-Token` (vide = pas d'en-tete).
    # Doit correspondre a OCR_RUNTIME_TOKEN cote runtime. Ne jamais journaliser.
    OCR_SHARED_SECRET: str = ""
    OCR_MAX_CONCURRENCY: int = 1
    OCR_MAX_PAGES: int = 5
    # Plafonds par page (PDF et images), appliques avant tout envoi au runtime.
    # Garder alignes sur ocr-runtime/runtime_config.yaml.
    OCR_MAX_PAGE_PIXELS: int = 25_000_000
    OCR_MAX_PAGE_DIMENSION_PX: int = 8000
    # Redressement (deskew) applique par le runtime, PDF et images confondus.
    OCR_USE_DOC_ORIENTATION_CLASSIFY: bool = True
    # Debit max des imports de CV (qui declenchent l'OCR) par utilisateur et par
    # appareil et par minute (0 = desactive). Applique AVANT toute lecture du
    # fichier : l'OCR n'a qu'un seul slot, voir OCR-02 dans ocr_audit.html.
    CV_IMPORT_RATE_LIMIT_PER_MINUTE: int = 3
    CV_IMPORT_DEVICE_RATE_LIMIT_PER_MINUTE: int = 5
    # Jobs d'import (POST /api/cv/import/jobs) : echeance globale du pipeline
    # complet (upload -> JSON en base), threads de traitement, et duree de
    # conservation du resultat dans MongoDB (index TTL sur expires_at).
    CV_IMPORT_TIMEOUT_SECONDS: float = 120.0
    CV_IMPORT_WORKERS: int = 2
    CV_IMPORT_JOB_TTL_HOURS: int = 24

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
    def gemini_is_configured(self) -> bool:
        return bool(self.gemini_api_keys and self.GEMINI_MODEL.strip())

    @property
    def gemini_api_keys(self) -> List[str]:
        """Cle principale, pool CSV et cles numerotees, sans doublon ni vide."""
        return _unique_csv([self.GEMINI_API_KEY, *self.GEMINI_API_KEYS.split(","),
                            self.GEMINI_API_KEY_1, self.GEMINI_API_KEY_2, self.GEMINI_API_KEY_3])

    @property
    def gemini_models(self) -> List[str]:
        """GEMINI_MODEL puis les replis, sans doublon ni entree vide."""
        return _unique_csv([self.GEMINI_MODEL, *self.GEMINI_FALLBACK_MODELS.split(",")])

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
