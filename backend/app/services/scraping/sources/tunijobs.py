"""Source de scraping TuniJobs (https://www.tunijobs.com).

Structure verifiee empiriquement le 2026-08-29 (voir plan_scraping.md section 0) :
listing rendu cote serveur sous `/jobs?page=N` (Next.js + Tailwind, classes
utilitaires stables sur plusieurs pages observees), pages detail exposant un
bloc JSON-LD `schema.org/JobPosting` complet.

Le listing ne donne qu'une date de publication approximative ("il y a 9
jours") : la page detail est donc TOUJOURS visitee (`needs_detail` renvoie
`True`) pour recuperer la date exacte (`datePosted`), la localisation et la
description completes - le listing sert uniquement a lister les offres et a
estimer une date grossiere pour la decision d'arret anticipe de pagination
(voir `runner.py`).
"""

from __future__ import annotations

import logging
from typing import Dict, Iterator, List, Optional
from urllib.parse import urljoin

from selectolax.parser import HTMLParser, Node

from app.services.cv_text import strip_accents
from app.services.scraping.base import ListingPage, RawOffer, ScrapingSource
from app.services.scraping.errors import ParsingError, SourceUnavailableError, UnexpectedStructureError
from app.services.scraping.http import HttpFetcher
from app.services.scraping.jsonld import extract_job_posting

logger = logging.getLogger("tunwork.scraping")

_NO_VALUE_MARKERS = {"", "-", "—", "–", "n/a", "non precise", "non précisé"}


def _clean_meta_value(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    stripped = value.strip()
    if strip_accents(stripped).lower() in _NO_VALUE_MARKERS:
        return None
    return stripped


def _card_container(anchor: Node) -> Optional[Node]:
    """Remonte du lien titre vers le conteneur de carte qui porte grille meta + competences + date."""
    node = anchor
    for _ in range(3):
        if node.parent is None:
            return None
        node = node.parent
    return node


def _extract_card_meta(card: Node) -> Dict[str, str]:
    """Lit les boites `label / valeur` de la grille meta d'une carte de listing."""
    meta: Dict[str, str] = {}
    for box in card.css("div"):
        paragraphs = box.css("p")
        if len(paragraphs) != 2:
            continue
        label = paragraphs[0].text(strip=True)
        value = paragraphs[1].text(strip=True)
        if label and value:
            meta[strip_accents(label).lower()] = value
    return meta


def _extract_card_skills(card: Node) -> List[str]:
    skills: List[str] = []
    for chip in card.css("div.flex.flex-wrap div"):
        text = chip.text(strip=True)
        if not text or "de plus" in strip_accents(text).lower():
            continue
        skills.append(text)
    return skills


def _extract_card_publication_raw(card: Node) -> Optional[str]:
    for span in card.css("span"):
        text = span.text(strip=True)
        if text.lower().startswith("publi"):
            return text.split(":", 1)[1].strip() if ":" in text else text
    return None


def _extract_detail_meta(html: str) -> Dict[str, str]:
    """Lit les boites `label / valeur` (mise en page differente de celle du listing) de la page detail."""
    tree = HTMLParser(html)
    meta: Dict[str, str] = {}
    for paragraph in tree.css("p"):
        classes = paragraph.attributes.get("class") or ""
        if "text-gray-500" not in classes:
            continue
        label = paragraph.text(strip=True)
        sibling = paragraph.next
        while sibling is not None and getattr(sibling, "tag", None) != "p":
            sibling = sibling.next
        if sibling is None:
            continue
        value = sibling.text(strip=True)
        if label and value:
            meta[strip_accents(label).lower()] = value
    return meta


def _location_from_json_ld(posting: Dict[str, object]) -> Optional[str]:
    location = posting.get("jobLocation")
    if not isinstance(location, dict):
        return None
    address = location.get("address")
    if not isinstance(address, dict):
        return None
    parts = [address.get("addressLocality"), address.get("addressRegion")]
    parts = [str(part).strip() for part in parts if part]
    return ", ".join(parts) if parts else None


class TuniJobsSource(ScrapingSource):
    slug = "tunijobs"
    label = "TuniJobs"
    base_url = "https://www.tunijobs.com"

    LISTING_PATH = "/jobs"

    def iter_listing_pages(self, fetcher: HttpFetcher, max_pages: int) -> Iterator[ListingPage]:
        for page_number in range(1, max_pages + 1):
            url = f"{self.base_url}{self.LISTING_PATH}?page={page_number}"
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

        for title_node in tree.css('a[href*="/company/"] h3'):
            anchor = title_node.parent
            href = anchor.attributes.get("href") if anchor is not None else None
            if not href or href in seen_hrefs:
                continue
            seen_hrefs.add(href)

            card = _card_container(anchor)
            if card is None:
                logger.debug("scraping.tunijobs.card_container_not_found href=%s", href)
                continue

            try:
                title = title_node.text(strip=True)
                company_container = anchor.parent
                company_node = company_container.css_first("p.text-gray-700") if company_container else None
                meta = _extract_card_meta(card)

                offers.append(
                    RawOffer(
                        title=title,
                        source_url=urljoin(self.base_url, href),
                        source=self.slug,
                        company_name=company_node.text(strip=True) if company_node else None,
                        contract_type=_clean_meta_value(meta.get("type d'emploi")),
                        experience_level=_clean_meta_value(meta.get("experience")),
                        skills=_extract_card_skills(card),
                        publication_date_raw=_extract_card_publication_raw(card),
                    )
                )
            except Exception as exc:  # noqa: BLE001 - une carte cassee ne doit pas arreter tout le listing
                logger.warning("scraping.tunijobs.card_parse_error href=%s error=%s", href, exc)
                continue

        return offers

    def needs_detail(self, offer: RawOffer) -> bool:
        # Le listing ne donne qu'une date approximative ; la date exacte
        # (JSON-LD `datePosted`), la localisation et la description completes
        # ne sont disponibles que sur la page detail.
        return True

    def parse_detail(self, html: str, offer: RawOffer) -> RawOffer:
        posting = extract_job_posting(html)
        if posting is None:
            raise ParsingError(f"Bloc JSON-LD JobPosting introuvable sur {offer.source_url}")

        meta = _extract_detail_meta(html)

        if posting.get("title"):
            offer.title = str(posting["title"])
        if posting.get("description"):
            offer.description_html = str(posting["description"])
        if isinstance(posting.get("hiringOrganization"), dict) and posting["hiringOrganization"].get("name"):
            offer.company_name = str(posting["hiringOrganization"]["name"])
        if posting.get("datePosted"):
            offer.publication_date_raw = str(posting["datePosted"])
        if posting.get("validThrough"):
            offer.expiration_date_raw = str(posting["validThrough"])

        json_ld_skills = posting.get("skills")
        if isinstance(json_ld_skills, list) and json_ld_skills:
            merged = list(offer.skills)
            for skill in json_ld_skills:
                if isinstance(skill, str) and skill not in merged:
                    merged.append(skill)
            offer.skills = merged

        location = _location_from_json_ld(posting)
        if location:
            offer.location = location

        contract_type = _clean_meta_value(meta.get("type d'emploi"))
        if contract_type:
            offer.contract_type = contract_type
        experience_level = _clean_meta_value(meta.get("experience"))
        if experience_level:
            offer.experience_level = experience_level
        education_level = _clean_meta_value(meta.get("niveau d'etude"))
        if education_level:
            offer.education_level = education_level

        return offer
