"""Validateurs partages par plusieurs schemas du domaine CV."""

import re
from typing import Optional

URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)
HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def validate_optional_url(value: Optional[str]) -> Optional[str]:
    """Normalise et valide une URL optionnelle (http/https uniquement)."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if not URL_RE.match(cleaned):
        raise ValueError("URL invalide : elle doit commencer par http:// ou https://.")
    return cleaned


def validate_date_range(
    start_date, end_date, is_current: bool = False
) -> None:
    """Verifie la coherence d'une plage de dates (leve ValueError sinon)."""
    if is_current and end_date is not None:
        raise ValueError("Une entree en cours ne doit pas avoir de date de fin.")
    if start_date and end_date and end_date < start_date:
        raise ValueError("La date de fin doit etre posterieure a la date de debut.")
