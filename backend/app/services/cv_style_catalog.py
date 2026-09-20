"""Catalogue des reglages de mise en forme (bouton Design).

Servi par l'API plutot que code en dur dans le frontend : les palettes,
polices et mises en page doivent pouvoir evoluer sans redeploiement du
client, et les avertissements ATS doivent rester alignes avec ceux de
`cv_audit_service` (meme source de verite pour le meme sujet).

Aucun appel IA ici : le panneau Design est entierement deterministe, ce qui
lui permet de rendre son effet instantanement.

Les niveaux ATS n'interdisent jamais un choix : ils informent (voir la regle
produit "les avertissements ATS informent, ils ne bloquent jamais un choix
esthetique").
"""

import re
from typing import Any, Dict, List

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

# "safe" : lu sans difficulte par les ATS. "ok" : sans probleme connu.
# "risk" : peut degrader la lecture automatique - affiche avec un
# avertissement explicite, jamais bloque.
AtsLevel = str

PALETTES: List[Dict[str, Any]] = [
    {"key": "mono", "label": "Noir & Blanc", "primary": "#000000", "accent": "#000000", "text": "#111111", "register": "Neutre absolu", "ats": "safe"},
    {"key": "anthracite", "label": "Gris anthracite", "primary": "#374151", "accent": "#6B7280", "text": "#1F2937", "register": "Sobre", "ats": "safe"},
    {"key": "corporate", "label": "Bleu corporate", "primary": "#1E3A5F", "accent": "#2563EB", "text": "#1F2937", "register": "Classique", "ats": "ok"},
    {"key": "navy", "label": "Marine profond", "primary": "#0F172A", "accent": "#334155", "text": "#0F172A", "register": "Sérieux", "ats": "ok"},
    {"key": "tech", "label": "Bleu tech", "primary": "#0369A1", "accent": "#0EA5E9", "text": "#1E293B", "register": "Moderne / IT", "ats": "ok"},
    {"key": "emerald", "label": "Vert émeraude", "primary": "#065F46", "accent": "#10B981", "text": "#1F2937", "register": "Santé, ESG", "ats": "ok"},
    {"key": "teal", "label": "Teal", "primary": "#0F766E", "accent": "#14B8A6", "text": "#134E4A", "register": "Moderne", "ats": "ok"},
    {"key": "bordeaux", "label": "Bordeaux", "primary": "#7F1D1D", "accent": "#B91C1C", "text": "#1F2937", "register": "Juridique, académique", "ats": "ok"},
    {"key": "violet", "label": "Violet", "primary": "#5B21B6", "accent": "#8B5CF6", "text": "#1E1B4B", "register": "Créatif, produit", "ats": "risk"},
    {"key": "terracotta", "label": "Orange terracotta", "primary": "#9A3412", "accent": "#EA580C", "text": "#292524", "register": "Créatif, marketing", "ats": "risk"},
]

FONT_PAIRS: List[Dict[str, Any]] = [
    {"key": "arial", "label": "Arial", "heading": "Arial", "body": "Arial", "register": "Sécurité maximale", "ats": "safe"},
    {"key": "georgia", "label": "Georgia / Arial", "heading": "Georgia", "body": "Arial", "register": "Classique", "ats": "safe"},
    {"key": "inter", "label": "Inter", "heading": "Inter", "body": "Inter", "register": "Moderne neutre", "ats": "ok"},
    {"key": "source", "label": "Source Sans 3", "heading": "Source Sans 3", "body": "Source Sans 3", "register": "Moderne lisible", "ats": "ok"},
    {"key": "lato", "label": "Lato", "heading": "Lato", "body": "Lato", "register": "Chaleureux", "ats": "ok"},
    {"key": "outfit", "label": "Outfit", "heading": "Outfit", "body": "Outfit", "register": "Moderne", "ats": "ok"},
    {"key": "poppins", "label": "Poppins", "heading": "Poppins", "body": "Poppins", "register": "Créatif", "ats": "ok"},
    {"key": "roboto", "label": "Roboto", "heading": "Roboto", "body": "Roboto", "register": "Technique", "ats": "ok"},
    {"key": "plex", "label": "IBM Plex Sans", "heading": "IBM Plex Sans", "body": "IBM Plex Sans", "register": "Ingénierie", "ats": "ok"},
    {"key": "merriweather", "label": "Merriweather / Source Sans 3", "heading": "Merriweather", "body": "Source Sans 3", "register": "Éditorial", "ats": "ok"},
    {"key": "playfair", "label": "Playfair Display / Lato", "heading": "Playfair Display", "body": "Lato", "register": "Créatif, direction", "ats": "risk"},
    {"key": "garamond", "label": "EB Garamond", "heading": "EB Garamond", "body": "EB Garamond", "register": "Académique", "ats": "risk"},
]

LAYOUTS: List[Dict[str, Any]] = [
    {
        "key": "single",
        "label": "Une colonne",
        "description": "Flux linéaire classique",
        "ats": "safe",
    },
    {
        "key": "two_column",
        "label": "Deux colonnes",
        "description": "Compétences et langues dans une colonne étroite",
        "ats": "risk",
    },
    {
        "key": "sidebar",
        "label": "Bandeau latéral coloré",
        "description": "Colonne colorée à gauche",
        "ats": "risk",
    },
    {
        "key": "header_band",
        "label": "En-tête coloré",
        "description": "Bandeau titre pleine largeur, corps sur une colonne",
        "ats": "ok",
    },
]

ATS_LAYOUT_WARNING = (
    "Cette mise en page peut être mal lue par certains logiciels de recrutement (ATS). "
    "Un export en une colonne reste disponible."
)

# Uniquement les reglages que le rendu React honore reellement (voir
# plan_modelcv.md, decouverte #1) : `DesignPanel.tsx` affiche cette liste de
# facon generique (une case a cocher par entree), donc toute cle ici promet
# implicitement un effet visuel. `show_contact_icons`, `show_skill_bars`,
# `show_page_numbers` et `show_watermark` etaient proposees sans qu'aucun
# layout/section ne les consulte - retirees jusqu'a implementation reelle,
# plutot que de les rendre operantes en urgence sans les avoir concues (une
# frise/un filigrane pese sur la pagination, hors perimetre de ce lot).
# Le champ Pydantic correspondant reste accepte (retro-compatibilite d'un CV
# qui l'aurait deja enregistre), seule cette liste - donc le controle
# utilisateur - change.
VISUAL_TOGGLES: List[Dict[str, Any]] = [
    {"key": "show_photo", "label": "Photo de profil", "caution": "Selon le pays de candidature : à proscrire aux États-Unis et au Royaume-Uni, attendue en Allemagne."},
    {"key": "show_section_dividers", "label": "Séparateurs de section", "caution": None},
    {"key": "show_timeline", "label": "Frise chronologique", "caution": "Décorative : l'information doit rester lisible sans elle."},
]

DENSITY_CONTROLS: List[Dict[str, Any]] = [
    {
        "key": "body_size_pt",
        "label": "Taille du corps",
        "control": "slider",
        "min": 9,
        "max": 12,
        "step": 0.5,
        "default": 10.5,
        "unit": "pt",
    },
    {
        "key": "line_height",
        "label": "Interlignage",
        "control": "segmented",
        "options": [
            {"value": "compact", "label": "Compact"},
            {"value": "balanced", "label": "Équilibré"},
            {"value": "airy", "label": "Aéré"},
        ],
        "default": "balanced",
    },
    {
        "key": "margins",
        "label": "Marges",
        "control": "segmented",
        "options": [
            {"value": "narrow", "label": "Étroites"},
            {"value": "normal", "label": "Normales"},
            {"value": "wide", "label": "Larges"},
        ],
        "default": "normal",
    },
    {
        "key": "section_gap_px",
        "label": "Espacement entre sections",
        "control": "slider",
        "min": 4,
        "max": 20,
        "step": 1,
        "default": 14,
        "unit": "px",
    },
    {
        "key": "target_length",
        "label": "Longueur cible",
        "control": "segmented",
        "options": [
            {"value": "one_page", "label": "1 page"},
            {"value": "two_pages", "label": "2 pages"},
            {"value": "auto", "label": "Automatique"},
        ],
        "default": "auto",
    },
]

# Prereglages d'ordre des sections : repondent a des situations de
# candidature reelles, pas a des gouts.
SECTION_ORDER_PRESETS: List[Dict[str, Any]] = [
    {
        "key": "junior",
        "label": "Profil junior",
        "hint": "Formation avant expérience",
        "order": ["summary", "education", "experiences", "skills", "languages", "certifications", "projects", "custom"],
    },
    {
        "key": "experienced",
        "label": "Profil expérimenté",
        "hint": "Expérience d'abord",
        "order": ["summary", "experiences", "education", "skills", "languages", "certifications", "projects", "custom"],
    },
    {
        "key": "reconversion",
        "label": "Reconversion",
        "hint": "Compétences d'abord",
        "order": ["summary", "skills", "experiences", "education", "projects", "certifications", "languages", "custom"],
    },
]

SECTION_LABELS: Dict[str, str] = {
    "summary": "Profil professionnel",
    "experiences": "Expériences",
    "education": "Formation",
    "skills": "Compétences",
    "languages": "Langues",
    "certifications": "Certifications",
    "projects": "Projets",
    "custom": "Autres sections",
}


def _relative_luminance(hex_color: str) -> float:
    """Luminance relative WCAG d'une couleur #rrggbb."""
    value = hex_color.lstrip("#")
    channels = [int(value[index : index + 2], 16) / 255 for index in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(foreground: str, background: str = "#FFFFFF") -> float:
    """Rapport de contraste WCAG entre deux couleurs (1 a 21)."""
    light = _relative_luminance(foreground)
    dark = _relative_luminance(background)
    if light < dark:
        light, dark = dark, light
    return round((light + 0.05) / (dark + 0.05), 2)


def darken(hex_color: str, factor: float = 0.72) -> str:
    """Assombrit une couleur, pour proposer une variante conforme AA."""
    value = hex_color.lstrip("#")
    channels = [int(value[index : index + 2], 16) for index in (0, 2, 4)]
    return "#{0:02X}{1:02X}{2:02X}".format(*[max(0, min(255, int(c * factor))) for c in channels])


def accessible_variant(hex_color: str, minimum: float = 4.5) -> Dict[str, Any]:
    """Verifie le contraste d'une couleur sur fond blanc et propose une correction.

    Le CV est imprime/exporte sur fond blanc : c'est la seule reference utile
    ici, inutile de traiter le theme sombre de l'interface.
    """
    ratio = contrast_ratio(hex_color)
    if ratio >= minimum:
        return {"color": hex_color, "ratio": ratio, "passes": True, "suggestion": None}

    candidate = hex_color
    for _ in range(8):
        candidate = darken(candidate)
        if contrast_ratio(candidate) >= minimum:
            break
    return {
        "color": hex_color,
        "ratio": ratio,
        "passes": False,
        "suggestion": candidate,
    }


def catalog() -> Dict[str, Any]:
    """Catalogue complet, statique et donc cacheable cote client."""
    return {
        "palettes": PALETTES,
        "font_pairs": FONT_PAIRS,
        "layouts": LAYOUTS,
        "layout_ats_warning": ATS_LAYOUT_WARNING,
        "visual_toggles": VISUAL_TOGGLES,
        "density_controls": DENSITY_CONTROLS,
        "section_order_presets": SECTION_ORDER_PRESETS,
        "section_labels": SECTION_LABELS,
    }
