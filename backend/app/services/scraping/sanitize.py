"""Sanitization XSS de la description HTML d'une offre scrapee.

`description_html` provient d'un site tiers et est ensuite rendue chez le
candidat via `dangerouslySetInnerHTML` (voir frontend `app/jobs/[id]`) : ne
JAMAIS stocker de HTML externe non assaini (plan_scraping.md sections 15/20).

Utilise `nh3` (liaison Rust du sanitizer Ammonia, meme famille que celui
utilise par ex. par Zulip pour ce cas d'usage precis) plutot qu'un filtrage
maison : une allow-list d'attributs/URLs ecrite a la main est un terrain
classique de contournement XSS (attributs sur mesure, schemas d'URL
alternatifs, entites imbriquees...).
"""

from __future__ import annotations

from typing import Optional

import nh3

_ALLOWED_TAGS = {"p", "br", "ul", "ol", "li", "strong", "em", "b", "i", "h3", "h4", "a"}
_ALLOWED_ATTRIBUTES = {"a": {"href"}}
_ALLOWED_URL_SCHEMES = {"http", "https", "mailto"}


def sanitize_html(raw_html: Optional[str]) -> Optional[str]:
    """Retourne `raw_html` reduit a une allow-list stricte de balises/attributs, ou `None`."""
    if not raw_html or not raw_html.strip():
        return None
    cleaned = nh3.clean(
        raw_html,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        url_schemes=_ALLOWED_URL_SCHEMES,
        link_rel="noopener noreferrer nofollow",
    )
    return cleaned.strip() or None
