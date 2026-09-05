"""Contrat commun a toute source de scraping.

`ScrapingSource` est le point d'extension pour ajouter une nouvelle source
(voir plan_scraping.md section 5) : implementer les methodes ci-dessous et
l'enregistrer dans `sources/__init__.py::SOURCE_REGISTRY` suffit, aucune
autre partie du pipeline (normalisation, deduplication, persistance, runs,
API, UI) n'a besoin d'etre modifiee.

Les dates restent des chaines brutes (`*_raw`) au niveau de `RawOffer` : leur
format varie par source (ISO 8601 dans le JSON-LD, texte francais dans un
DOM de listing) et le parsing est la responsabilite de `normalizer.py`, pas
de chaque source.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Iterator, List, Optional

from app.services.scraping.http import HttpFetcher


@dataclass
class RawOffer:
    """Offre telle qu'extraite d'une source, avant normalisation.

    Seuls `title` et `source_url` sont garantis non vides : une source ne
    fournissant pas un champ (ex. niveau d'etudes) laisse la valeur a `None`
    plutot que de faire echouer tout le parsing de l'offre.
    """

    title: str
    source_url: str
    source: str
    company_name: Optional[str] = None
    description_html: Optional[str] = None
    description_text: Optional[str] = None
    category: Optional[str] = None
    location: Optional[str] = None
    contract_type: Optional[str] = None
    experience_level: Optional[str] = None
    education_level: Optional[str] = None
    skills: List[str] = field(default_factory=list)
    publication_date_raw: Optional[str] = None
    expiration_date_raw: Optional[str] = None
    source_reference: Optional[str] = None
    external_id: Optional[str] = None


@dataclass
class ListingPage:
    page_number: int
    url: str
    html: str


class ScrapingSource(ABC):
    """Une source d'offres d'emploi scrapable (un site)."""

    slug: str
    label: str
    base_url: str

    @abstractmethod
    def iter_listing_pages(self, fetcher: HttpFetcher, max_pages: int) -> Iterator[ListingPage]:
        """Genere les pages de listing dans l'ordre (la plus recente d'abord).

        Doit lever `errors.SourceBlockedError`/`SourceUnavailableError` si la
        source est inaccessible plutot que de retourner silencieusement une
        sequence vide (voir plan_scraping.md section 12 : un 200 vide n'est
        pas un succes).
        """

    @abstractmethod
    def parse_listing(self, html: str) -> List[RawOffer]:
        """Extrait les offres visibles sur une page de listing."""

    def needs_detail(self, offer: RawOffer) -> bool:
        """Indique si une requete supplementaire vers la page detail est necessaire.

        Par defaut, le listing suffit (pas de requete detail) : chaque source
        surcharge ce comportement si son listing est incomplet.
        """
        return False

    def parse_detail(self, html: str, offer: RawOffer) -> RawOffer:
        """Complete `offer` avec les informations de sa page detail.

        Implementation par defaut : aucun changement (source sans page detail
        exploitee).
        """
        return offer
