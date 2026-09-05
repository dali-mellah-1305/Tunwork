"""Source de scraping Keejob (https://www.keejob.com).

Structure verifiee empiriquement le 2026-09-01 (voir Tjob.md sections 10/22) :
listing rendu cote serveur sous `/offres-emploi/?page=N` (Tailwind, classes
utilitaires stables), une offre par `article`. Contrairement a TuniJobs et
TunisieTravail, la page detail ne porte PAS de bloc JSON-LD `schema.org/
JobPosting` standard exploitable : elle embarque un JSON proprietaire minimal
(titre/description HTML uniquement, sans metadonnees), donc `jsonld.py` n'est
pas utilise ici. L'extraction du detail repose sur les paires `<h3>Label</h3>`
+ valeur (texte ou badge) partageant le meme conteneur `<div>`, et sur le
conteneur de description `div.prose` (classe Tailwind Typography, stable).

Le listing fournit deja l'essentiel (titre, entreprise, contrat, secteur,
localisation, date de publication relative, identifiant numerique via
l'URL) : la page detail vient completer description, reference, niveau
d'etudes et experience - `needs_detail()` retourne donc toujours `True`.
"""

from __future__ import annotations

import logging
import re
from typing import Dict, Iterator, List, Optional
from urllib.parse import urljoin

from selectolax.parser import HTMLParser, Node

from app.services.cv_text import strip_accents
from app.services.scraping.base import ListingPage, RawOffer, ScrapingSource
from app.services.scraping.errors import ParsingError, SourceUnavailableError, UnexpectedStructureError
from app.services.scraping.http import HttpFetcher

logger = logging.getLogger("tunwork.scraping")

_ID_FROM_HREF_RE = re.compile(r"/offres-emploi/(\d+)/")

_CONTRACT_KEYWORDS = ("cdi", "cdd", "sivp", "stage", "freelance", "interim", "saisonnier", "pfe")

# Cle = libelle normalise (sans accents, minuscules) du `<h3>` de la page
# detail -> champ `RawOffer` correspondant. "Disponibilite", "Langues" et
# "Salaire propose" n'ont pas d'equivalent dans le modele du projet et sont
# volontairement ignores (voir Tjob.md section 19), plutot que forces dans un
# champ qui ne leur correspond pas.
_DETAIL_LABELS = {
    "date de publication": "publication_date_raw",
    "lieu de travail": "location",
    "type de contrat": "contract_type",
    "experience requise": "experience_level",
    "niveau d'etudes": "education_level",
    "reference": "source_reference",
    "secteur d'activite": "category",
}


def _classify_tag(text: str) -> str:
    """'contract' | 'salary' | 'industry' - heuristique portee de l'archive TtjoB (Tjob.md section 10)."""
    lowered = strip_accents(text).lower()
    if any(keyword in lowered for keyword in _CONTRACT_KEYWORDS):
        return "contract"
    if "tnd" in lowered or ("-" in text and any(char.isdigit() for char in text)):
        return "salary"
    return "industry"


def _extract_id(href: str) -> Optional[str]:
    match = _ID_FROM_HREF_RE.search(href)
    return match.group(1) if match else None


def _extract_listing_meta(article: Node) -> Dict[str, Optional[str]]:
    """Localisation et date, differenciees par l'icone Font Awesome (`fa-map-marker*` / `fa-clock`)."""
    location: Optional[str] = None
    publication_date_raw: Optional[str] = None
    for row in article.css("div.flex.items-center.whitespace-nowrap"):
        text = row.text(strip=True)
        if not text:
            continue
        icon = row.css_first("i")
        icon_classes = icon.attributes.get("class") or "" if icon is not None else ""
        if "fa-map-marker" in icon_classes:
            location = text
        elif "fa-clock" in icon_classes:
            publication_date_raw = text
    return {"location": location, "publication_date_raw": publication_date_raw}


def _extract_detail_meta(tree: HTMLParser) -> Dict[str, str]:
    """Lit les paires `<h3>Label</h3>` + valeur (meme conteneur `<div>`) de la page detail.

    Piloté depuis les libellés (plutôt que depuis les conteneurs `<div>`, qui
    s'imbriquent) pour ne jamais associer un label a un texte issu d'un autre
    bloc.
    """
    meta: Dict[str, str] = {}
    for label_node in tree.css("h3.text-sm.font-medium"):
        label = label_node.text(strip=True)
        container = label_node.parent
        if not label or container is None:
            continue
        full_text = container.text(separator=" ", deep=True)
        value = full_text.replace(label, "", 1).strip()
        if value:
            meta[strip_accents(label).lower()] = value
    return meta


class KeejobSource(ScrapingSource):
    slug = "keejob"
    label = "Keejob"
    base_url = "https://www.keejob.com"

    LISTING_PATH = "/offres-emploi/"

    def iter_listing_pages(self, fetcher: HttpFetcher, max_pages: int) -> Iterator[ListingPage]:
        for page_number in range(1, max_pages + 1):
            base = f"{self.base_url}{self.LISTING_PATH}"
            url = f"{base}?page={page_number}" if page_number > 1 else base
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
            title_link = article.css_first("h2 a")
            if title_link is None:
                logger.debug("scraping.keejob.title_link_not_found")
                continue
            href = title_link.attributes.get("href")
            if not href or href in seen_hrefs:
                continue
            seen_hrefs.add(href)

            try:
                company_link = article.css_first('p a[href*="/companies/"]')

                contract_type: Optional[str] = None
                industry: Optional[str] = None
                for tag in article.css("span.inline-flex.items-center"):
                    text = tag.text(strip=True)
                    if not text:
                        continue
                    kind = _classify_tag(text)
                    if kind == "contract" and contract_type is None:
                        contract_type = text
                    elif kind == "industry" and industry is None:
                        industry = text

                listing_meta = _extract_listing_meta(article)

                offers.append(
                    RawOffer(
                        title=title_link.text(strip=True),
                        source_url=urljoin(self.base_url, href),
                        source=self.slug,
                        company_name=company_link.text(strip=True) if company_link else None,
                        category=industry,
                        location=listing_meta["location"],
                        contract_type=contract_type,
                        publication_date_raw=listing_meta["publication_date_raw"],
                        external_id=_extract_id(href),
                    )
                )
            except Exception as exc:  # noqa: BLE001 - une carte cassee ne doit pas arreter tout le listing
                logger.warning("scraping.keejob.card_parse_error href=%s error=%s", href, exc)
                continue

        return offers

    def needs_detail(self, offer: RawOffer) -> bool:
        # Description, reference, niveau d'etudes et experience ne sont
        # disponibles que sur la page detail (voir docstring du module).
        return True

    def parse_detail(self, html: str, offer: RawOffer) -> RawOffer:
        tree = HTMLParser(html)

        h1 = tree.css_first("h1")
        if h1 is not None:
            title = h1.text(strip=True)
            if title:
                offer.title = title

        if not offer.company_name:
            company_link = tree.css_first('a[href*="/companies/"]')
            if company_link is not None:
                offer.company_name = company_link.text(strip=True)

        meta = _extract_detail_meta(tree)
        for label_key, field_name in _DETAIL_LABELS.items():
            value = meta.get(label_key)
            if value and not getattr(offer, field_name, None):
                setattr(offer, field_name, value)

        description_node = tree.css_first("div.prose")
        if description_node is not None:
            offer.description_html = description_node.html
        elif not offer.description_html:
            raise ParsingError(f"Description introuvable sur {offer.source_url}")

        return offer
