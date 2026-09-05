"""Registre des sources de scraping disponibles.

Ajouter une source = l'implementer dans un module ici (voir `base.ScrapingSource`)
et l'ajouter a `SOURCE_REGISTRY` : aucune autre partie du pipeline n'a besoin
d'etre modifiee (voir plan_scraping.md section 5).
"""

from typing import Dict, Type

from app.services.scraping.base import ScrapingSource
from app.services.scraping.sources.keejob import KeejobSource
from app.services.scraping.sources.tunijobs import TuniJobsSource
from app.services.scraping.sources.tunisietravail import TunisieTravailSource

SOURCE_REGISTRY: Dict[str, Type[ScrapingSource]] = {
    TuniJobsSource.slug: TuniJobsSource,
    TunisieTravailSource.slug: TunisieTravailSource,
    KeejobSource.slug: KeejobSource,
}


def get_source(slug: str) -> ScrapingSource:
    source_class = SOURCE_REGISTRY.get(slug)
    if source_class is None:
        raise KeyError(f"Source de scraping inconnue : {slug}")
    return source_class()


def list_source_slugs() -> list:
    return list(SOURCE_REGISTRY.keys())
