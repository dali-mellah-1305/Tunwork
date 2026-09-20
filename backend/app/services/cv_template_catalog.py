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
    "cavi": "Collection créative",
    "executive": "Exécutif",
    "ats_canadian": "Canadien ATS",
    "europass": "Europass / Style européen",
}

# ---------------------------------------------------------------------------
# Publics vises : classification par PROFIL de candidat, orthogonale a la
# famille (qui, elle, decrit la mise en page). Un candidat ne cherche pas
# "un modele Europass", il cherche "un modele pour mon stage de fin d'etudes" :
# `family` sert au filtrage expert, `audiences` au filtrage de premier niveau.
#
# Chaque modele porte des tags FINS (`audiences`), et les GROUPES ci-dessous
# les regroupent en categories affichables. Ajouter une categorie = ajouter
# une entree a AUDIENCE_GROUPS (et les tags manquants a AUDIENCE_LABELS) :
# aucun code de filtrage, cote serveur comme cote client, n'a a changer.
# ---------------------------------------------------------------------------

AUDIENCE_LABELS: Dict[str, str] = {
    "student": "Étudiant",
    "intern": "Stage / PFE",
    "graduate": "Jeune diplômé",
    "apprentice": "Alternant",
    "junior": "Profil junior",
    "freelance": "Freelance",
    "expert": "Expert confirmé",
    "manager": "Manager / Cadre",
    "senior": "Profil senior",
    "job_seeker": "Recherche d'emploi",
    "international": "Candidature internationale",
}

AUDIENCE_GROUPS: List[Dict[str, Any]] = [
    {
        "id": "early_career",
        # ID historique preserve (voir plan_modelcv.md §7.2) : seuls le libelle
        # et `audience_kind` (semantique produit) changent, jamais cet id, dont
        # depend deja `template.audience_groups` sur chaque modele.
        "label": "CV Étudiant",
        "audience_kind": "student",
        "description": "Études en cours, premier emploi, stage ou PFE, alternance, mission freelance.",
        "audiences": ["student", "intern", "graduate", "apprentice", "junior", "freelance"],
        "display_order": 1,
    },
    {
        "id": "experienced",
        "label": "CV Professionnel",
        "audience_kind": "professional",
        "description": "Parcours confirmé, poste d'encadrement, recherche active ou candidature à l'international.",
        "audiences": ["expert", "manager", "senior", "job_seeker", "international"],
        "display_order": 2,
    },
]

_GROUPS_BY_AUDIENCE: Dict[str, List[str]] = {}
for _group in AUDIENCE_GROUPS:
    for _audience in _group["audiences"]:
        assert _audience in AUDIENCE_LABELS, "Tag de public inconnu : {0}".format(_audience)
        _GROUPS_BY_AUDIENCE.setdefault(_audience, []).append(_group["id"])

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
        "audiences": ["expert", "manager", "job_seeker"],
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
        # Seul modele des deux categories : la colonne laterale coloree sert
        # aussi bien un portfolio de freelance qu'un profil encadrant.
        "audiences": ["expert", "manager", "freelance"],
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
        "audiences": ["senior", "expert", "manager"],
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
        "audiences": ["job_seeker", "expert", "international"],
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
        "audiences": ["job_seeker", "expert", "international"],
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
        # Le "une page" sans photo est le format attendu pour une candidature
        # de stage ou de premier emploi.
        "audiences": ["student", "intern", "graduate", "junior"],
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
        # Formations et langues en avant, experiences en retrait : exactement
        # l'equilibre d'un dossier etudiant / alternance.
        "audiences": ["student", "intern", "graduate", "apprentice"],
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
        "audiences": ["student", "graduate", "junior", "freelance"],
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
        # "Parcours riche" : la densite ne sert que s'il y a beaucoup a dire.
        "audiences": ["expert", "job_seeker", "senior", "international"],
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


# Les huit compositions Cavi sont distinctes des neuf gabarits historiques.
CAVI_VARIANTS = [
    ('modern', 'Moderne', 'En-tête compact et sections soulignées, inspiré du modèle Modern de Cavi.', '#0284c7', 'single', 'ok'),
    ('executive', 'Exécutif Centré', 'En-tête centré, double filet et typographie éditoriale.', '#0f766e', 'single', 'ok'),
    ('creative', 'Créatif', 'Colonne latérale colorée pour les compétences et les langues.', '#7c3aed', 'sidebar', 'risk'),
    ('ats', 'ATS Essentiel', 'Colonne unique sans photo, titres simples et texte sélectionnable.', '#111827', 'single', 'safe'),
    ('nordic', 'Nordique', 'Cartes claires et blocs de formation et compétences en deux colonnes.', '#334155', 'two_column', 'risk'),
    ('minimalist', 'Minimaliste', 'Composition suisse épurée, filets fins et espace blanc.', '#1e293b', 'two_column', 'ok'),
    ('tech_dark', 'Tech Sombre', 'En-tête sombre et accents techniques, contenu sur fond clair.', '#0f172a', 'header_band', 'ok'),
    ('compact_pro', 'Compact Pro', 'Sections denses, repères chronologiques et colonne complémentaire.', '#2563eb', 'two_column', 'risk'),
]

for _index, (_key, _name, _description, _color, _layout, _ats) in enumerate(CAVI_VARIANTS):
    TEMPLATES.append({
        "id": "cavi_" + _key, "name": _name, "slug": "cavi-" + _key,
        "family": "cavi", "description": _description,
        "target_markets": ["TN", "FR", "CA", "US", "INT"],
        "audiences": ["student", "intern", "junior", "freelance", "expert", "manager", "international"],
        "ats_level": _ats, "photo_allowed": _key != "ats", "layout_type": _layout,
        "supported_languages": ["fr", "en"], "preview_variant": "cavi_" + _key,
        "renderer": "cavi", "display_order": 10 + _index,
        "design_preset": {
            "primary_color": _color, "accent_color": _color, "text_color": "#1F2937",
            "font": "Inter", "heading_font": "Georgia" if _key == "executive" else "Inter",
            "layout": _layout, "columns": 2 if _layout in ("sidebar", "two_column") else 1,
            "density": "compact" if _key == "compact_pro" else "comfortable",
            "show_photo": _key != "ats", "show_contact_icons": _key != "ats",
            "show_section_dividers": True,
        },
    })

_REGISTRY_BY_ID: Dict[str, Dict[str, Any]] = {entry["id"]: entry for entry in TEMPLATES}

assert DEFAULT_TEMPLATE_ID in _REGISTRY_BY_ID, "DEFAULT_TEMPLATE_ID doit exister dans le registre."

# Un modele sans public rattache serait invisible des que l'utilisateur
# choisit une categorie : la faute doit se voir au demarrage, pas en
# production sur une grille vide.
for _entry in TEMPLATES:
    assert _entry.get("audiences"), "Modele sans public vise : {0}".format(_entry["id"])
    for _tag in _entry["audiences"]:
        assert _tag in AUDIENCE_LABELS, "Tag de public inconnu sur {0} : {1}".format(_entry["id"], _tag)
    assert _GROUPS_BY_AUDIENCE.keys() & set(_entry["audiences"]), (
        "Modele rattache a aucune categorie : {0}".format(_entry["id"])
    )


def _audience_groups_for(audiences: List[str]) -> List[str]:
    """Groupes (categories affichables) auxquels appartient un jeu de tags.

    Ordre stable, calque sur `AUDIENCE_GROUPS` : deux modeles partageant les
    memes groupes les listent toujours dans le meme ordre.
    """
    matched = {group_id for audience in audiences for group_id in _GROUPS_BY_AUDIENCE.get(audience, ())}
    return [group["id"] for group in AUDIENCE_GROUPS if group["id"] in matched]


def audience_groups() -> List[Dict[str, Any]]:
    """Categories de profil proposees a l'etape "Choisir le modele".

    Expose aussi les libelles des tags de chaque groupe, pour que l'interface
    puisse decrire une categorie ("Étudiant, Stage / PFE, Jeune diplômé...")
    sans dupliquer AUDIENCE_LABELS.
    """
    return [
        {
            "id": group["id"],
            "label": group["label"],
            "audience_kind": group["audience_kind"],
            "description": group["description"],
            "audiences": group["audiences"],
            "audience_labels": [AUDIENCE_LABELS[audience] for audience in group["audiences"]],
            "display_order": group["display_order"],
        }
        for group in sorted(AUDIENCE_GROUPS, key=lambda group: group["display_order"])
    ]


def design_preset(template_id: Optional[str]) -> Dict[str, Any]:
    """Preset de `design_settings` porte par un modele (copie defensive).

    Reste un detail d'implementation serveur : il n'est jamais expose tel quel
    par l'API de catalogue. Seuls `PATCH /cv/{id}/style` (qui l'ecrit) et
    `GET /cv/{id}/style/preview` (qui le simule) y accedent, via cet accesseur
    unique - ils ne peuvent donc pas appliquer deux presets differents pour un
    meme modele.
    """
    return dict(get_template(template_id)["design_preset"])


def design_settings_for(current: Optional[Dict[str, Any]], template_id: str) -> Dict[str, Any]:
    """Reglages de mise en forme qu'obtiendrait `current` en adoptant `template_id`.

    Repond a l'apercu SANS rien ecrire : c'est ce qui garantit que l'apercu
    d'un modele montre exactement ce que sa selection produira (voir
    plan4.md §9). Un modele n'est pas qu'un composant de rendu - couleurs,
    police, colonnes et frise viennent de son preset, sans lequel deux
    modeles d'une meme famille paraitraient identiques.
    """
    merged = dict(current or {})
    merged.update(design_preset(template_id))
    return merged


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
    audiences = entry["audiences"]
    return {
        "id": entry["id"],
        "name": name,
        "slug": entry["slug"],
        "family": entry["family"],
        "family_label": FAMILY_LABELS[entry["family"]],
        "description": description,
        "target_markets": entry["target_markets"],
        "audiences": audiences,
        # Libelles prets a afficher sur la carte ("Étudiant • Stage / PFE …") :
        # le client n'a pas a maintenir un second dictionnaire de traduction.
        "audience_labels": [AUDIENCE_LABELS[audience] for audience in audiences],
        # Groupes DERIVES des tags, jamais saisis a la main : un modele ne peut
        # pas se retrouver dans une categorie qui ne correspond a aucun de ses
        # publics. C'est ce champ que le filtre de l'interface interroge.
        "audience_groups": _audience_groups_for(audiences),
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


def is_active_template(db: Database, template_id: str) -> bool:
    """Vrai si `template_id` est connu ET actif (registre + override admin).

    Distinct de `is_known_template` : un modele retire du catalogue reste
    connu (lecture/export du CV qui l'utilise deja), mais ne doit plus
    pouvoir etre choisi par `PATCH /cv/{id}/style` - voir §14.6 du plan de
    refonte ("le endpoint de style verifie le modele effectivement actif").
    """
    if template_id not in _REGISTRY_BY_ID:
        return False
    override = _overrides_by_id(db).get(template_id, {})
    return override.get("active", True)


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


def recommend(db: Database, cv: Cv) -> Optional[Tuple[Dict[str, Any], str]]:
    """Recommandation deterministe (aucun appel IA) fondee sur `country_profile`
    et, pour la Tunisie, le niveau d'experience du candidat.

    Purement indicative : ne restreint jamais le choix (voir plan4.md §8).
    Renvoie `None` quand aucun signal fiable n'est disponible, OU quand le
    modele identifie par les regles ci-dessous a ete desactive depuis par un
    administrateur - recommander un modele qui n'apparait plus dans la
    bibliotheque serait une impasse (voir §2.5 / §14.6 du plan de refonte).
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

    # Meme source que la bibliotheque (registre + overrides admin fusionnes) :
    # une recommandation ne doit jamais pointer vers un id absent de ce que le
    # candidat peut effectivement voir/choisir.
    active_entries = {entry["id"]: entry for entry in list_templates(db)}
    entry = active_entries.get(template_id)
    if entry is None:
        return None

    return (entry, reason)
