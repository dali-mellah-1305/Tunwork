"""Calcul de la cle de deduplication d'une offre normalisee (voir plan_scraping.md section 6).

Priorite decroissante : identifiant stable fourni par la source, reference
d'offre, URL canonique, puis fingerprint deterministe en dernier recours. Le
titre seul n'est jamais utilise comme cle. La cle retenue est stockee dans
`JobOffer.dedup_key`, et l'unicite est garantie cote base par l'index
compose `(source, dedup_key)` (voir `app/database/mongo.py`).
"""

from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, Optional

from app.services.cv_text import strip_accents

_SPACE_RE = re.compile(r"\s+")


def _fold(value: Optional[str]) -> str:
    if not value:
        return ""
    return _SPACE_RE.sub(" ", strip_accents(value).lower()).strip()


def compute_dedup_key(normalized: Dict[str, Any]) -> str:
    """Retourne la cle de deduplication d'une offre normalisee (dict de `normalizer.normalize_offer`)."""
    external_id = normalized.get("external_id")
    if external_id:
        return f"external:{_fold(external_id)}"

    source_reference = normalized.get("source_reference")
    if source_reference:
        return f"reference:{_fold(source_reference)}"

    source_url = normalized.get("source_url")
    if source_url:
        return f"url:{source_url.lower()}"

    publication_date = normalized.get("publication_date")
    fingerprint_input = "|".join(
        [
            _fold(normalized.get("title")),
            _fold(normalized.get("company_name")),
            _fold(normalized.get("location")),
            publication_date.isoformat() if publication_date else "",
        ]
    )
    digest = hashlib.sha256(fingerprint_input.encode("utf-8")).hexdigest()
    return f"fingerprint:{digest}"
