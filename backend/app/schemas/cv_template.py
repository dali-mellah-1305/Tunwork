"""Schemas de la bibliotheque de modeles de CV (etape "Choisir le modele").

Le catalogue (donnees) vit dans `app/services/cv_template_catalog.py` - ce
module ne fait que decrire la forme exposee par l'API, dans le meme esprit
que `schemas/cv_improve.py` pour le catalogue de style.
"""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.common import HEX_COLOR_RE
from app.schemas.cv import CountryProfile

TemplateFamily = Literal["executive", "ats_canadian", "europass", "cavi"]
# Signification produit d'une categorie de profil, ORTHOGONALE a son `id`
# historique (`early_career`/`experienced`, jamais renomme - voir
# plan_modelcv.md §7.2). Facultatif : un ancien backend ne le sert pas encore,
# et le frontend doit rester utilisable (libelle du groupe) sans ce champ.
AudienceKind = Literal["student", "professional"]
TemplateAtsLevel = Literal["safe", "ok", "risk"]
TemplateLayoutType = Literal["single", "two_column", "sidebar", "header_band"]
TemplateRenderer = Literal["executive", "ats", "europass", "cavi"]

# Publics vises (voir cv_template_catalog.AUDIENCE_LABELS) : tags fins portes
# par chaque modele. Les CATEGORIES affichees dans l'interface en sont
# derivees (cv_template_catalog.AUDIENCE_GROUPS) - ajouter une categorie ne
# touche donc pas ce Literal.
TemplateAudience = Literal[
    "student",
    "intern",
    "graduate",
    "apprentice",
    "junior",
    "freelance",
    "expert",
    "manager",
    "senior",
    "job_seeker",
    "international",
]


class CvTemplateRead(BaseModel):
    """Un modele de CV tel qu'expose par l'API (registre + overrides admin fusionnes).

    Ne porte jamais `design_preset` : c'est un detail d'application cote
    serveur (`PATCH /cv/{id}/style`), pas une caracteristique a afficher.
    """

    id: str
    name: str
    slug: str
    family: TemplateFamily
    family_label: str
    description: str
    target_markets: List[CountryProfile] = Field(default_factory=list)
    # Profils auxquels le modele convient, du plus fin au plus agrege :
    # `audiences` (tags) -> `audience_labels` (prets a afficher sur la carte)
    # -> `audience_groups` (ids des categories, ce que le filtre interroge).
    audiences: List[TemplateAudience] = Field(default_factory=list)
    audience_labels: List[str] = Field(default_factory=list)
    audience_groups: List[str] = Field(default_factory=list)
    ats_level: TemplateAtsLevel
    photo_allowed: bool
    layout_type: TemplateLayoutType
    columns: int
    page_format: Literal["A4"] = "A4"
    supported_languages: List[str] = Field(default_factory=list)
    preview_variant: str
    # Deux teintes representatives du preset, pour la vignette de la
    # bibliotheque (voir plan4.md §8.2) - PAS le preset complet (police,
    # interrupteurs...), qui reste un detail d'application serveur.
    preview_primary_color: str = Field(..., pattern=HEX_COLOR_RE.pattern)
    preview_accent_color: str = Field(..., pattern=HEX_COLOR_RE.pattern)
    renderer: TemplateRenderer
    active: bool = True
    display_order: int = 0


class TemplateAudienceGroupRead(BaseModel):
    """Une categorie de profil proposee a l'etape "Choisir le modele".

    Servie par l'API plutot que codee en dur dans l'interface : ajouter une
    troisieme categorie reste alors une modification de `AUDIENCE_GROUPS`,
    sans deploiement frontend.
    """

    id: str
    label: str
    audience_kind: Optional[AudienceKind] = None
    description: str
    audiences: List[TemplateAudience] = Field(default_factory=list)
    audience_labels: List[str] = Field(default_factory=list)
    display_order: int = 0


class TemplateRecommendationRead(BaseModel):
    """Recommandation deterministe (pas d'IA), fondee sur `country_profile` et
    le profil du candidat. Purement indicative - voir plan4.md §8."""

    template: CvTemplateRead
    reason: str
