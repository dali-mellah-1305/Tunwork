from pydantic import BaseModel, Field
from typing import List, Optional, Literal

class ScrapingConfig(BaseModel):
    source: Literal['Keejob', 'TunisieTravail', 'Les deux'] = 'Les deux'
    date_filter: Optional[str] = Field(default=None, description="Date in format DD/MM/YYYY")
    pages: int = Field(default=3, ge=1, le=100)
    mode: Literal['Rapide (Listing)', 'Complet (Détails)'] = 'Complet (Détails)'
    delay: float = Field(default=0.5, ge=0.0, le=5.0)

class ScrapingStatus(BaseModel):
    status: str
    logs: List[str]
    inserted: int
    dups: int
    sources_used: str

class EmailConfig(BaseModel):
    max_jobs: int = 10
