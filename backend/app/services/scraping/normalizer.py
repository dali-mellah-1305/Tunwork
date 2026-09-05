"""Normalisation des offres brutes avant persistance (voir plan_scraping.md section 15).

Un seul point d'entree, `normalize_offer(raw)`, qui retourne un dict pret a
etre complete (dedup_key, status, timestamps) puis transforme en `JobOffer`.
Toute la logique specifique a une source (selecteurs, JSON-LD) reste dans
`sources/` ; ce module ne connait que des chaines brutes.
"""

from __future__ import annotations

import html as html_module
import re
from datetime import date, datetime, timezone
from typing import Dict, List, Optional
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from selectolax.parser import HTMLParser

from app.services.scraping.base import RawOffer
from app.services.scraping.sanitize import sanitize_html

_WHITESPACE_RE = re.compile(r"\s+")
_TRACKING_PARAM_PREFIXES = ("utm_", "fbclid", "gclid", "ref_src")

_FRENCH_MONTHS = {
    "janvier": 1, "fevrier": 2, "février": 2, "mars": 3, "avril": 4, "mai": 5,
    "juin": 6, "juillet": 7, "aout": 8, "août": 8, "septembre": 9,
    "octobre": 10, "novembre": 11, "decembre": 12, "décembre": 12,
}

_FRENCH_DATE_RE = re.compile(
    r"(\d{1,2})\s+(" + "|".join(_FRENCH_MONTHS.keys()) + r")\s+(\d{4})", re.IGNORECASE
)

# Formats relatifs grossiers observes sur les listings (ex. TuniJobs :
# "Publié : il y a 9 jours" / "il y a un an") : suffisent a decider d'un arret
# anticipe de la pagination (plan_scraping.md section 8), la date precise
# retenue en stockage venant de la page detail (JSON-LD `datePosted`) quand
# elle existe.
_RELATIVE_RE = re.compile(
    r"il y a\s+(un|une|\d+)\s*(jour|jours|semaine|semaines|mois|an|ans|annee|annees|année|années)",
    re.IGNORECASE,
)
_RELATIVE_UNIT_DAYS = {
    "jour": 1, "jours": 1,
    "semaine": 7, "semaines": 7,
    "mois": 30,
    "an": 365, "ans": 365, "annee": 365, "annees": 365, "année": 365, "années": 365,
}


def normalize_whitespace(text: Optional[str]) -> Optional[str]:
    if text is None:
        return None
    unescaped = html_module.unescape(text)
    collapsed = _WHITESPACE_RE.sub(" ", unescaped).strip()
    return collapsed or None


def html_to_text(html_content: Optional[str]) -> Optional[str]:
    """Extrait le texte brut d'un fragment HTML, pour la recherche/l'indexation."""
    if not html_content:
        return None
    tree = HTMLParser(html_content)
    body = tree.body
    text = body.text(separator=" ", deep=True) if body is not None else tree.root.text(separator=" ", deep=True)
    return normalize_whitespace(text)


def normalize_url(url: str) -> str:
    """Canonicalise une URL : schema https, host en minuscules, sans parametres de tracking ni slash final."""
    parts = urlsplit(url.strip())
    scheme = "https" if parts.scheme in ("", "http", "https") else parts.scheme
    netloc = parts.netloc.lower()
    path = parts.path.rstrip("/") or "/"
    query_pairs = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith(_TRACKING_PARAM_PREFIXES)
    ]
    query = urlencode(query_pairs)
    return urlunsplit((scheme, netloc, path, query, ""))


def parse_flexible_date(raw: Optional[str], *, reference: Optional[date] = None) -> Optional[date]:
    """Parse une date de publication dans les formats rencontres sur les sources visees.

    Supporte : ISO 8601 (avec ou sans heure/`Z`, format JSON-LD), texte
    francais ("20 juin 2026"), et expressions relatives ("Aujourd'hui",
    "Hier", "il y a 3 jours") frequentes sur les listings de jobboards.
    """
    if not raw:
        return None
    text = raw.strip()
    if not text:
        return None

    reference = reference or datetime.now(timezone.utc).date()

    iso_candidate = text[:-1] + "+00:00" if text.endswith("Z") else text
    try:
        return datetime.fromisoformat(iso_candidate).date()
    except ValueError:
        pass
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        pass

    lowered = text.lower()
    if "aujourd" in lowered:
        return reference
    if "hier" in lowered:
        from datetime import timedelta

        return reference - timedelta(days=1)
    relative_match = _RELATIVE_RE.search(lowered)
    if relative_match:
        from datetime import timedelta

        raw_quantity, unit = relative_match.groups()
        quantity = 1 if raw_quantity in ("un", "une") else int(raw_quantity)
        days = quantity * _RELATIVE_UNIT_DAYS.get(unit, 0)
        return reference - timedelta(days=days)

    french_match = _FRENCH_DATE_RE.search(lowered)
    if french_match:
        day, month_name, year = french_match.groups()
        month = _FRENCH_MONTHS.get(month_name)
        if month:
            try:
                return date(int(year), month, int(day))
            except ValueError:
                return None
    return None


def normalize_offer(raw: RawOffer) -> Dict[str, object]:
    """Transforme une `RawOffer` en dict de champs normalises (sans dedup_key/status/timestamps)."""
    description_html = sanitize_html(raw.description_html) if raw.description_html else None
    description_text = normalize_whitespace(raw.description_text) or html_to_text(description_html)

    skills: List[str] = []
    seen_skills = set()
    for skill in raw.skills:
        normalized = normalize_whitespace(skill)
        if normalized and normalized.lower() not in seen_skills:
            seen_skills.add(normalized.lower())
            skills.append(normalized)

    return {
        "title": normalize_whitespace(raw.title) or raw.title.strip(),
        "company_name": normalize_whitespace(raw.company_name),
        "description_html": description_html,
        "description_text": description_text,
        "category": normalize_whitespace(raw.category),
        "location": normalize_whitespace(raw.location),
        "contract_type": normalize_whitespace(raw.contract_type),
        "experience_level": normalize_whitespace(raw.experience_level),
        "education_level": normalize_whitespace(raw.education_level),
        "skills": skills,
        "publication_date": parse_flexible_date(raw.publication_date_raw),
        "expiration_date": parse_flexible_date(raw.expiration_date_raw),
        "source": raw.source,
        "source_url": normalize_url(raw.source_url),
        "source_reference": normalize_whitespace(raw.source_reference),
        "external_id": normalize_whitespace(raw.external_id),
    }
