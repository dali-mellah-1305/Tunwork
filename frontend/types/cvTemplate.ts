/** Bibliotheque de modeles de CV (etape "Choisir le modele de CV").
 *
 * Miroir de `backend/app/schemas/cv_template.py` - le catalogue lui-meme vit
 * cote serveur (`services/cv_template_catalog.py`), ce fichier ne fait que
 * typer la reponse de l'API.
 */

export type TemplateFamily = "executive" | "ats_canadian" | "europass";
export type TemplateAtsLevel = "safe" | "ok" | "risk";
export type TemplateLayoutType = "single" | "two_column" | "sidebar" | "header_band";
export type TemplateRendererKey = "executive" | "ats" | "europass";

export interface CvTemplate {
  id: string;
  name: string;
  slug: string;
  family: TemplateFamily;
  family_label: string;
  description: string;
  target_markets: string[];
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
