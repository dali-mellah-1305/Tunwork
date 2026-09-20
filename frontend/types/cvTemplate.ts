/** Bibliotheque de modeles de CV (etape "Choisir le modele de CV").
 *
 * Miroir de `backend/app/schemas/cv_template.py` - le catalogue lui-meme vit
 * cote serveur (`services/cv_template_catalog.py`), ce fichier ne fait que
 * typer la reponse de l'API.
 */

export type TemplateFamily = "executive" | "ats_canadian" | "europass" | "cavi";
export type TemplateAtsLevel = "safe" | "ok" | "risk";
export type TemplateLayoutType = "single" | "two_column" | "sidebar" | "header_band";
export type TemplateRendererKey = "executive" | "ats" | "europass" | "cavi";

/** Tags de public portes par un modele (voir cv_template_catalog.AUDIENCE_LABELS). */
export type TemplateAudience =
  | "student"
  | "intern"
  | "graduate"
  | "apprentice"
  | "junior"
  | "freelance"
  | "expert"
  | "manager"
  | "senior"
  | "job_seeker"
  | "international";

/**
 * Categorie de profil affichee comme filtre principal de la bibliotheque.
 *
 * Volontairement PAS une union litterale : les groupes sont servis par
 * `GET /cv-templates/audience-groups`, ce qui permet d'en ajouter un
 * troisieme cote serveur sans toucher au frontend. Le filtrage compare
 * `CvTemplate.audience_groups` a `TemplateAudienceGroup.id`.
 */
/** Signification produit d'une categorie, orthogonale a son `id` historique
 * (early_career/experienced). Facultatif : un backend plus ancien ne le sert
 * pas encore, et le filtre reste utilisable via `label` seul dans ce cas. */
export type AudienceKind = "student" | "professional";

export interface TemplateAudienceGroup {
  id: string;
  label: string;
  audience_kind?: AudienceKind;
  description: string;
  audiences: TemplateAudience[];
  audience_labels: string[];
  display_order: number;
}

export interface CvTemplate {
  id: string;
  name: string;
  slug: string;
  family: TemplateFamily;
  family_label: string;
  description: string;
  target_markets: string[];
  /** Profils vises, du plus fin au plus agrege. `audience_groups` porte les
   * ids de categories : c'est le seul champ interroge par le filtre (jamais
   * le nom du modele, jamais sa famille). */
  audiences: TemplateAudience[];
  audience_labels: string[];
  audience_groups: string[];
  ats_level: TemplateAtsLevel;
  photo_allowed: boolean;
  layout_type: TemplateLayoutType;
  columns: number;
  page_format: "A4";
  supported_languages: string[];
  preview_variant: string;
  /** Deux teintes representatives du preset, pour la vignette (pas le preset complet). */
  preview_primary_color: string;
  preview_accent_color: string;
  renderer: TemplateRendererKey;
  active: boolean;
  display_order: number;
}

export interface TemplateRecommendation {
  template: CvTemplate;
  reason: string;
}
