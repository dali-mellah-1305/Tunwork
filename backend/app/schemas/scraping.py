"""Schemas du monitoring et du declenchement du scraping (espace admin)."""

from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

PeriodMode = Literal["today", "custom"]
ScrapingRunStatus = Literal["running", "success", "partial_success", "failed"]

# Plage maximale d'une periode personnalisee : garde-fou contre un crawl
# quasi illimite demande par erreur (voir plan_scraping.md section 7).
MAX_CUSTOM_PERIOD_DAYS = 90


class ScrapingStartRequest(BaseModel):
    # Liste (jamais vide, cf. `min_length`) plutot qu'une source unique : la
    # checklist admin permet de selectionner un ou plusieurs sites en une
    # seule demande (voir `admin_scraping.py::start_scraping`, qui demarre un
    # run independant par site). Ne jamais faire confiance uniquement au
    # controle cote client : revalide ici, cote serveur.
    sources: List[str] = Field(..., min_length=1)
    period_mode: PeriodMode
    start_date: Optional[date] = None
    end_date: Optional[date] = None

    @model_validator(mode="after")
    def _validate_period(self) -> "ScrapingStartRequest":
        # Ne jamais faire confiance uniquement aux dates envoyees par le
        # frontend (deja validees cote client, revalidees ici cote serveur).
        if self.period_mode == "custom":
            if self.start_date is None or self.end_date is None:
                raise ValueError("Une periode personnalisee requiert une date de debut et une date de fin.")
            if self.start_date > self.end_date:
                raise ValueError("La date de debut doit etre anterieure ou egale a la date de fin.")
            if self.end_date > date.today():
                raise ValueError("La date de fin ne peut pas etre dans le futur.")
            if (self.end_date - self.start_date).days > MAX_CUSTOM_PERIOD_DAYS:
                raise ValueError(f"La periode ne peut pas depasser {MAX_CUSTOM_PERIOD_DAYS} jours.")
        return self


class ScrapingStartResult(BaseModel):
    """Issue du demarrage pour UN site de la selection multi-sites.

    `run_id`/`status` sont `None` quand ce site n'a pas pu demarrer (ex. un
    run est deja actif pour lui) : `error` porte alors le message lisible.
    Un echec sur un site n'empeche jamais les autres d'etre traites (voir
    `admin_scraping.py::start_scraping`).
    """

    source: str
    run_id: Optional[int] = None
    status: Optional[ScrapingRunStatus] = None
    error: Optional[str] = None


class ScrapingStartResponse(BaseModel):
    results: List[ScrapingStartResult]


class ScrapingRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    status: ScrapingRunStatus
    started_at: datetime
    finished_at: Optional[datetime] = None
    period_mode: PeriodMode
    requested_start_date: Optional[date] = None
    requested_end_date: Optional[date] = None
    pages_processed: int
    offers_found: int
    offers_created: int
    offers_updated: int
    offers_unchanged: int
    duplicates_found: int
    offers_failed: int
    offers_out_of_range: int
    error_count: int
    last_error: Optional[str] = None
    errors_sample: List[str] = []
    created_by: int


class PaginatedScrapingRuns(BaseModel):
    items: List[ScrapingRunRead]
    total: int
    page: int
    page_size: int


class ScrapingSourceInfo(BaseModel):
    slug: str
    label: str
