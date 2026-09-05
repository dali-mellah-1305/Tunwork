"""Source de scraping TunisieTravail (https://www.tunisietravail.net).

Structure verifiee empiriquement le 2026-09-01 (voir Tjob.md sections 9/22) :
listing WordPress classique, une offre par `article`, pagination `/page/N/`
(page 1 = racine du site). Le listing ne donne qu'un titre/URL et une date
grossiere (mois/annee, ex. "Sep, 2026") : aucune entreprise, localisation ou
description exploitable n'y figure. La page detail expose en revanche un
bloc JSON-LD `schema.org/JobPosting` complet (titre, description texte brut,
date exacte `datePosted`, organisation, identifiant numerique, localisation)
- meme strategie que TuniJobs (`sources/tunijobs.py`) : le listing sert
uniquement a enumerer les offres, la page detail est TOUJOURS visitee.

Le `description` du JSON-LD observe ici est un extrait en texte brut (pas de
balises HTML, contrairement a TuniJobs) : il alimente donc `description_text`,
pas `description_html`.

Les liens de categorie du DOM detail (`a[href*="/category/"]`) melangent
categories metier, tags geographiques et navigation ("a la une", "Entreprise
a la une") sans marqueur fiable pour les distinguer : `category` reste
volontairement non renseigne plutot que de deviner via une heuristique
fragile (voir Tjob.md section 9).
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Iterator, List, Optional
from urllib.parse import urljoin

from selectolax.parser import HTMLParser

from app.services.scraping.base import ListingPage, RawOffer, ScrapingSource
from app.services.scraping.errors import ParsingError, SourceUnavailableError, UnexpectedStructureError
from app.services.scraping.http import HttpFetcher
from app.services.scraping.jsonld import extract_job_posting

logger = logging.getLogger("tunwork.scraping")


def _location_from_json_ld(posting: Dict[str, Any]) -> Optional[str]:
    location = posting.get("jobLocation")
    if not isinstance(location, dict):
        return None
    address = location.get("address")
    if not isinstance(address, dict):
        return None
    # `addressLocality`/`addressRegion` sont parfois identiques ("Tunis"/"Tunis")
    # sur ce site : dict.fromkeys deduplique sans perturber l'ordre.
    parts = [str(part).strip() for part in (address.get("addressLocality"), address.get("addressRegion")) if part]
    parts = list(dict.fromkeys(parts))
    return ", ".join(parts) if parts else None


class TunisieTravailSource(ScrapingSource):
    slug = "tunisietravail"
    label = "TunisieTravail"
    base_url = "https://www.tunisietravail.net"

    def iter_listing_pages(self, fetcher: HttpFetcher, max_pages: int) -> Iterator[ListingPage]:
        for page_number in range(1, max_pages + 1):
            url = f"{self.base_url}/page/{page_number}/" if page_number > 1 else f"{self.base_url}/"
            result = fetcher.get(url)
            if result.status_code >= 500:
                raise SourceUnavailableError(f"Erreur serveur {result.status_code} sur {url}")
            if result.status_code >= 400:
                if page_number == 1:
                    raise SourceUnavailableError(f"HTTP {result.status_code} sur {url}")
                return

            offers = self.parse_listing(result.text)
            if not offers:
                if page_number == 1:
                    raise UnexpectedStructureError(
                        f"Aucune offre extraite sur la premiere page de listing ({url}) : "
                        "la structure du site a probablement change."
                    )
                return  # Fin naturelle de la pagination (page vide).

            yield ListingPage(page_number=page_number, url=url, html=result.text)

    def parse_listing(self, html: str) -> List[RawOffer]:
        tree = HTMLParser(html)
        offers: List[RawOffer] = []
        seen_hrefs = set()

        for article in tree.css("article"):
            link = article.css_first("h2 a")
            if link is None:
                logger.debug("scraping.tunisietravail.title_link_not_found")
                continue
            href = link.attributes.get("href")
            if not href or href in seen_hrefs:
                continue
            seen_hrefs.add(href)

            try:
                offers.append(
                    RawOffer(
                        title=link.text(strip=True),
                        source_url=urljoin(self.base_url, href),
                        source=self.slug,
                    )
                )
            except Exception as exc:  # noqa: BLE001 - une carte cassee ne doit pas arreter tout le listing
                logger.warning("scraping.tunisietravail.card_parse_error href=%s error=%s", href, exc)
                continue

        return offers

    def needs_detail(self, offer: RawOffer) -> bool:
        # Le listing ne fournit qu'un titre et une date grossiere ; entreprise,
        # description, date exacte et localisation ne viennent que du JSON-LD
        # de la page detail (voir docstring du module).
        return True

    def parse_detail(self, html: str, offer: RawOffer) -> RawOffer:
        posting = extract_job_posting(html)
        if posting is None:
            raise ParsingError(f"Bloc JSON-LD JobPosting introuvable sur {offer.source_url}")

        if posting.get("title"):
            offer.title = str(posting["title"])
        if posting.get("description"):
            # Texte brut sur ce site (pas de HTML) : voir docstring du module.
            offer.description_text = str(posting["description"])

        organization = posting.get("hiringOrganization")
        if isinstance(organization, dict) and organization.get("name"):
            offer.company_name = str(organization["name"])

        if posting.get("datePosted"):
            offer.publication_date_raw = str(posting["datePosted"])
        if posting.get("validThrough"):
            offer.expiration_date_raw = str(posting["validThrough"])

        identifier = posting.get("identifier")
        if isinstance(identifier, dict) and identifier.get("value"):
            offer.external_id = str(identifier["value"])

        location = _location_from_json_ld(posting)
        if location:
            offer.location = location

        return offer
