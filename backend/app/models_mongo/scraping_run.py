"""Modele de domaine execution de scraping (collection `scraping_runs`).

Un run "en cours" (`status == "running"`) sert de verrou anti-concurrence par
source : voir `app/services/scraping/repository.py::start_run` et l'index
partiel unique dans `app/database/mongo.py`.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict

STATUS_RUNNING = "running"
STATUS_SUCCESS = "success"
STATUS_PARTIAL_SUCCESS = "partial_success"
STATUS_FAILED = "failed"

PERIOD_TODAY = "today"
PERIOD_CUSTOM = "custom"


class ScrapingRun(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    status: str = STATUS_RUNNING

    started_at: datetime
    finished_at: Optional[datetime] = None

    period_mode: str
    requested_start_date: Optional[date] = None
    requested_end_date: Optional[date] = None

    pages_processed: int = 0
    offers_found: int = 0
    offers_created: int = 0
    offers_updated: int = 0
    offers_unchanged: int = 0
    duplicates_found: int = 0
    offers_failed: int = 0
    # Offres dont la publication_date exacte (connue apres normalisation, pas
    # l'estimation grossiere du listing) tombe hors de la periode demandee :
    # jamais persistees (voir runner.py::_within_requested_period).
    offers_out_of_range: int = 0
    error_count: int = 0
    last_error: Optional[str] = None
    errors_sample: List[str] = []

    created_by: int

    @classmethod
    def from_document(cls, document: Dict[str, Any]) -> "ScrapingRun":
        flat = {key: value for key, value in document.items() if key != "_id"}
        return cls(id=document["_id"], **flat)

    def to_document(self) -> Dict[str, Any]:
        return {
            "_id": self.id,
            "source": self.source,
            "status": self.status,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "period_mode": self.period_mode,
            "requested_start_date": self.requested_start_date.isoformat() if self.requested_start_date else None,
            "requested_end_date": self.requested_end_date.isoformat() if self.requested_end_date else None,
            "pages_processed": self.pages_processed,
            "offers_found": self.offers_found,
            "offers_created": self.offers_created,
            "offers_updated": self.offers_updated,
            "offers_unchanged": self.offers_unchanged,
            "duplicates_found": self.duplicates_found,
            "offers_failed": self.offers_failed,
            "offers_out_of_range": self.offers_out_of_range,
            "error_count": self.error_count,
            "last_error": self.last_error,
            "errors_sample": self.errors_sample,
            "created_by": self.created_by,
        }
