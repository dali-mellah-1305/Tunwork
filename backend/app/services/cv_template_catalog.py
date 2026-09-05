"""Catalogue des modeles de CV (bibliotheque de gabarits).

Registry Python versionne avec le code : chaque modele pointe un composant
de rendu React (`renderer`) et un preset de `design_settings`, deux elements
qui doivent evoluer ensemble - ils n'ont donc pas leur place dans une
collection Mongo geree independamment (meme raisonnement que
`cv_style_catalog.py`, dont ce module reprend le vocabulaire ATS `safe/ok/risk`
pour un meme sujet).

Seuls `active`, `display_order`, `name` et `description` sont surchargeables
en base (collection `cv_template_overrides`), afin qu'une administration
future puisse desactiver ou reordonner un modele sans deploiement - sans
toucher au registre, qui reste la seule source de verite sur l'existence
d'un modele et sur son rendu.
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

from pymongo.database import Database

from app.models_mongo.cv import DEFAULT_TEMPLATE_ID, Cv

logger = logging.getLogger("tunwork")

TEMPLATE_OVERRIDES_COLLECTION = "cv_template_overrides"

# Marches geres par `country_profile` (voir schemas/cv.py::CountryProfile) :
# le catalogue reutilise cette enumeration plutot que d'en definir une seconde.
_ATS_MARKET_COUNTRIES = ("CA", "US")
_EUROPASS_MARKET_COUNTRIES = ("FR", "DE", "INT")
_EXECUTIVE_MARKET_COUNTRIES = ("TN",)

FAMILY_LABELS: Dict[str, str] = {
    "executive": "Exécutif",
    "ats_canadian": "Canadien ATS",
    "europass": "Europass / Style européen",
}

# ---------------------------------------------------------------------------
# Registre : source de verite. Les 3 familles imposees par la specification
# produit, 3 variantes chacune - voir plan4.md §4.
# ---------------------------------------------------------------------------

TEMPLATES: List[Dict[str, Any]] = [
    # --- Famille Exécutif ---------------------------------------------------
    {
        "id": "executive_classic",
        "name": "Exécutif Classique",
        "slug": "executive-classic",
        "family": "executive",
        "description": "Deux colonnes sobres, lisibilité maximale pour un profil confirmé.",
        "target_markets": ["TN", "FR", "INT"],
        "ats_level": "risk",
        "photo_allowed": True,
        "layout_type": "two_column",
        "supported_languages": ["fr", "en"],
        "preview_variant": "executive_classic",
        "renderer": "executive",
        "display_order": 1,
        "design_preset": {
            "palette_key": "corporate",
            "primary_color": "#1E3A5F",
            "accent_color": "#2563EB",
            "text_color": "#1F2937",
            "font_pair_key": "georgia",
            "font": "Arial",
            "heading_font": "Georgia",
            "layout": "two_column",
            "columns": 2,
            "density": "comfortable",
            "show_photo": True,
            "show_timeline": False,
        },
    },
    {
        "id": "executive_modern",
        "name": "Exécutif Moderne",
        "slug": "executive-modern",
        "family": "executive",
        "description": "Colonne latérale colorée et frise chronologique des expériences.",
        "target_markets": ["TN", "FR", "INT"],
        "ats_level": "risk",
        "photo_allowed": True,
        "layout_type": "sidebar",
        "supported_languages": ["fr", "en"],
        "preview_variant": "executive_modern",
        "renderer": "executive",
        "display_order": 2,
        "design_preset": {
            "palette_key": "teal",
            "primary_color": "#0F766E",
            "accent_color": "#14B8A6",
            "text_color": "#134E4A",
            "font_pair_key": "inter",
            "font": "Inter",
            "heading_font": "Inter",
            "layout": "sidebar",
            "columns": 2,
            "density": "comfortable",
            "show_photo": True,
            "show_timeline": True,
        },
    },
    {
        "id": "executive_premium",
        "name": "Exécutif Premium",
        "slug": "executive-premium",
        "family": "executive",
        "description": "Registre le plus soutenu : sidebar, bandeau et frise, pour un profil senior.",
        "target_markets": ["TN", "INT"],
        "ats_level": "risk",
        "photo_allowed": True,
        "layout_type": "sidebar",
        "supported_languages": ["fr", "en"],
        "preview_variant": "executive_premium",
        "renderer": "executive",
        "display_order": 3,
        "design_preset": {
            "palette_key": "navy",
            "primary_color": "#0F172A",
            "accent_color": "#334155",
            "text_color": "#0F172A",
            "font_pair_key": "playfair",
            "font": "Lato",
            "heading_font": "Playfair Display",
            "layout": "sidebar",
            "columns": 2,
            "density": "spacious",
            "show_photo": True,
            "show_timeline": True,
            "show_section_dividers": True,
        },
    },
    # --- Famille Canadien ATS -------------------------------------------------
    {
        "id": "ats_canadian_classic",
        "name": "Canadien Classique ATS",
        "slug": "ats-canadian-classic",
        "family": "ats_canadian",
        "description": "Une colonne, sans élément graphique : lecture ATS maximale.",
        "target_markets": ["CA", "US"],
        "ats_level": "safe",
        "photo_allowed": False,
        "layout_type": "single",
        "supported_languages": ["fr", "en"],
        "preview_variant": "ats_canadian_classic",
        "renderer": "ats",
        "display_order": 4,
        "design_preset": {
            "palette_key": "mono",
            "primary_color": "#000000",
            "accent_color": "#000000",
            "text_color": "#111111",
            "font_pair_key": "arial",
            "font": "Arial",
            "heading_font": "Arial",
            "layout": "single",
            "columns": 1,
            "density": "comfortable",
            "show_photo": False,
            "show_contact_icons": False,
            "show_skill_bars": False,
            "show_section_dividers": False,
            "show_timeline": False,
            "show_watermark": False,
        },
    },
    {
        "id": "ats_canadian_modern",
        "name": "Canadien Moderne ATS",
        "slug": "ats-canadian-modern",
        "family": "ats_canadian",
        "description": "Une colonne, typographie contemporaine, toujours sans photo.",
        "target_markets": ["CA", "US"],
        "ats_level": "safe",
        "photo_allowed": False,
        "layout_type": "single",
        "supported_languages": ["fr", "en"],
        "preview_variant": "ats_canadian_modern",
        "renderer": "ats",
        "display_order": 5,
        "design_preset": {
            "palette_key": "anthracite",
            "primary_color": "#374151",
            "accent_color": "#6B7280",
            "text_color": "#1F2937",
            "font_pair_key": "inter",
            "font": "Inter",
            "heading_font": "Inter",
            "layout": "single",
            "columns": 1,
            "density": "comfortable",
            "show_photo": False,
            "show_contact_icons": False,
            "show_skill_bars": False,
            "show_section_dividers": True,
        },
    },
    {
        "id": "ats_canadian_minimal",
        "name": "Canadien Minimal ATS",
        "slug": "ats-canadian-minimal",
        "family": "ats_canadian",
        "description": "Version la plus compacte, pensée pour tenir sur une page.",
        "target_markets": ["CA", "US", "UK"],
        "ats_level": "safe",
        "photo_allowed": False,
        "layout_type": "single",
        "supported_languages": ["fr", "en"],
        "preview_variant": "ats_canadian_minimal",
        "renderer": "ats",
        "display_order": 6,
        "design_preset": {
            "palette_key": "mono",
            "primary_color": "#000000",
            "accent_color": "#000000",
            "text_color": "#111111",
            "font_pair_key": "arial",
            "font": "Arial",
            "heading_font": "Arial",
            "layout": "single",
            "columns": 1,
            "density": "compact",
            "target_length": "one_page",
            "show_photo": False,
            "show_contact_icons": False,
            "show_skill_bars": False,
            "show_section_dividers": False,
        },
    },
    # --- Famille Europass / style européen ------------------------------------
    {
        "id": "europass_classic",
        "name": "Europass Classique",
        "slug": "europass-classic",
        "family": "europass",
        "description": "Structure inspirée d'Europass, met en avant langues et formations.",
        "target_markets": ["FR", "DE", "INT"],
        "ats_level": "ok",
        "photo_allowed": True,
        "layout_type": "single",
        "supported_languages": ["fr", "en"],
        "preview_variant": "europass_classic",
        "renderer": "europass",
        "display_order": 7,
        "design_preset": {
            "palette_key": "corporate",
            "primary_color": "#1E3A5F",
            "accent_color": "#2563EB",
            "text_color": "#1F2937",
            "font_pair_key": "arial",
            "font": "Arial",
            "heading_font": "Arial",
            "layout": "single",
            "columns": 1,
            "density": "comfortable",
        },
    },
    {
        "id": "europass_modern",
        "name": "Europass Moderne",
        "slug": "europass-modern",
        "family": "europass",
        "description": "Bandeau d'en-tête coloré, présentation plus contemporaine.",
        "target_markets": ["FR", "DE", "INT"],
        "ats_level": "ok",
        "photo_allowed": True,
        "layout_type": "header_band",
        "supported_languages": ["fr", "en"],
        "preview_variant": "europass_modern",
        "renderer": "europass",
        "display_order": 8,
        "design_preset": {
            "palette_key": "tech",
            "primary_color": "#0369A1",
            "accent_color": "#0EA5E9",
            "text_color": "#1E293B",
            "font_pair_key": "source",
            "font": "Source Sans 3",
            "heading_font": "Source Sans 3",
            "layout": "header_band",
            "columns": 1,
            "density": "comfortable",
        },
    },
    {
        "id": "europass_compact",
        "name": "Europass Compact",
        "slug": "europass-compact",
        "family": "europass",
        "description": "Version dense, pour un parcours riche tenant sur peu de pages.",
        "target_markets": ["FR", "DE", "INT"],
        "ats_level": "ok",
        "photo_allowed": True,
        "layout_type": "single",
        "supported_languages": ["fr", "en"],
        "preview_variant": "europass_compact",
        "renderer": "europass",
        "display_order": 9,
        "design_preset": {
            "palette_key": "anthracite",
            "primary_color": "#374151",
            "accent_color": "#6B7280",
            "text_color": "#1F2937",
            "font_pair_key": "inter",
            "font": "Inter",
            "heading_font": "Inter",
            "layout": "single",
            "columns": 1,
            "density": "compact",
        },
    },
]

_REGISTRY_BY_ID: Dict[str, Dict[str, Any]] = {entry["id"]: entry for entry in TEMPLATES}

assert DEFAULT_TEMPLATE_ID in _REGISTRY_BY_ID, "DEFAULT_TEMPLATE_ID doit exister dans le registre."


def _public_entry(entry: Dict[str, Any], *, active: bool, display_order: int, name: str, description: str) -> Dict[str, Any]:
    """Vue publique d'un modele (registre + overrides fusionnes), sans `design_preset`.

    `design_preset` reste un detail d'implementation cote serveur (applique par
    `PATCH /cv/{id}/style`) : il n'a pas a etre expose tel quel par l'API de
    catalogue, qui ne decrit que les CARACTERISTIQUES d'un modele. Seules
    `preview_primary_color`/`preview_accent_color` en sont extraites : deux
    teintes representatives, necessaires a la vignette de la bibliotheque
    (voir plan4.md §8.2), qui ne revelent ni police ni interrupteurs.
    """
    layout_type = entry["layout_type"]
    preset = entry["design_preset"]
    return {
        "id": entry["id"],
        "name": name,
        "slug": entry["slug"],
        "family": entry["family"],
        "family_label": FAMILY_LABELS[entry["family"]],
        "description": description,
        "target_markets": entry["target_markets"],
        "ats_level": entry["ats_level"],
        "photo_allowed": entry["photo_allowed"],
        "layout_type": layout_type,
        "columns": 2 if layout_type in ("two_column", "sidebar") else 1,
        "page_format": "A4",
        "supported_languages": entry["supported_languages"],
        "preview_variant": entry["preview_variant"],
        "preview_primary_color": preset["primary_color"],
        "preview_accent_color": preset["accent_color"],
        "renderer": entry["renderer"],
        "active": active,
        "display_order": display_order,
    }


def is_known_template(template_id: str) -> bool:
    """Vrai si `template_id` existe dans le registre (independamment de `active`)."""
    return template_id in _REGISTRY_BY_ID


def get_template(template_id: Optional[str]) -> Dict[str, Any]:
    """Resout un modele par id dans le registre, avec repli sur le defaut.

    Ne leve jamais d'exception : un `template_id` inconnu (modele retire du
    registre depuis, faute de frappe, document corrompu) ne doit jamais faire
    echouer une lecture de CV - voir plan4.md §9.3.
    """
    entry = _REGISTRY_BY_ID.get(template_id or "")
    if entry is None:
        if template_id:
            logger.warning("Modele de CV inconnu ignore (repli sur le defaut) : %s", template_id)
        entry = _REGISTRY_BY_ID[DEFAULT_TEMPLATE_ID]
    return entry


def _overrides_by_id(db: Database) -> Dict[str, Dict[str, Any]]:
    return {doc["_id"]: doc for doc in db[TEMPLATE_OVERRIDES_COLLECTION].find({"_id": {"$in": list(_REGISTRY_BY_ID)}})}


def list_templates(db: Database, *, include_inactive: bool = False, include_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """Catalogue complet (registre + overrides admin), trie par `display_order`.

    `include_id` force la presence d'un modele precis meme s'il est inactif :
    sert a garder affichable, sur son propre CV, le modele qu'un candidat a
    deja choisi si un administrateur l'a depuis retire du catalogue (voir
    plan4.md §9.2 - "un CV qui l'utilise conserve sa relation et son rendu").
    """
    overrides = _overrides_by_id(db)
    results: List[Dict[str, Any]] = []
    for entry in TEMPLATES:
        override = overrides.get(entry["id"], {})
        active = override.get("active", True)
        if not active and not include_inactive and entry["id"] != include_id:
            continue
        results.append(
            _public_entry(
                entry,
                active=active,
                display_order=override.get("display_order", entry["display_order"]),
                name=override.get("name") or entry["name"],
                description=override.get("description") or entry["description"],
            )
        )
    results.sort(key=lambda item: item["display_order"])
    return results


def _experience_level_is_senior(cv: Cv) -> bool:
    if cv.target_experience_level in ("senior", "manager"):
        return True
    return bool(cv.years_experience and cv.years_experience >= 8)


def recommend(cv: Cv) -> Optional[Tuple[Dict[str, Any], str]]:
    """Recommandation deterministe (aucun appel IA) fondee sur `country_profile`
    et, pour la Tunisie, le niveau d'experience du candidat.

    Purement indicative : ne restreint jamais le choix (voir plan4.md §8).
    Renvoie `None` quand aucun signal fiable n'est disponible.
    """
    country = cv.country_profile

    if country in _ATS_MARKET_COUNTRIES:
        template_id = "ats_canadian_classic"
        reason = "Vous ciblez le Canada ou les États-Unis : un modèle optimisé pour les ATS est recommandé."
    elif country == "UK":
        template_id = "ats_canadian_minimal"
        reason = "Vous ciblez le Royaume-Uni : un modèle sans photo, optimisé pour les ATS, est recommandé."
    elif country in _EUROPASS_MARKET_COUNTRIES:
        template_id = "europass_classic"
        reason = "Vous ciblez l'Union européenne : un modèle inspiré d'Europass est recommandé."
    elif country in _EXECUTIVE_MARKET_COUNTRIES:
        template_id = "executive_premium" if _experience_level_is_senior(cv) else "executive_classic"
        reason = "Vous ciblez la Tunisie : un modèle exécutif, adapté à votre profil, est recommandé."
    else:
        return None

    entry = _REGISTRY_BY_ID[template_id]
    return (
        _public_entry(
            entry,
            active=True,
            display_order=entry["display_order"],
            name=entry["name"],
            description=entry["description"],
        ),
        reason,
    )
