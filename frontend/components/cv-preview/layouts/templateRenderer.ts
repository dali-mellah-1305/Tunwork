import type { TemplateRendererKey } from "@/types/cvTemplate";

/**
 * Mappe chaque `template_id` vers la CLE du composant de rendu qui doit
 * l'afficher. Miroir volontairement minimal du registre backend
 * (`services/cv_template_catalog.py::TEMPLATES[].renderer`) : seule cette
 * cle (3 valeurs possibles, stables) est dupliquee ici - pas le reste du
 * catalogue (nom, description, marches...), qui vient de l'API pour l'etape
 * de selection. `CvDocument` doit rester synchrone (page d'impression
 * capturee par Playwright, mesure de `useFitToOnePage`) : un appel reseau y
 * est exclu, d'ou ce petit repertoire local plutot qu'une resolution via API.
 *
 * A tenir a jour avec le registre backend quand un modele est ajoute ou
 * retire - un id absent ne casse jamais le rendu (repli sur
 * DEFAULT_RENDERER, meme logique que `cv_template_catalog.get_template`
 * cote serveur, voir plan4.md §9.3).
 */
const TEMPLATE_RENDERERS: Record<string, TemplateRendererKey> = {
  cavi_modern: "cavi",
  cavi_executive: "cavi",
  cavi_creative: "cavi",
  cavi_ats: "cavi",
  cavi_nordic: "cavi",
  cavi_minimalist: "cavi",
  cavi_tech_dark: "cavi",
  cavi_compact_pro: "cavi",
  executive_classic: "executive",
  executive_modern: "executive",
  executive_premium: "executive",
  ats_canadian_classic: "ats",
  ats_canadian_modern: "ats",
  ats_canadian_minimal: "ats",
  europass_classic: "europass",
  europass_modern: "europass",
  europass_compact: "europass",
};

const DEFAULT_RENDERER: TemplateRendererKey = "europass";

export function resolveRenderer(templateId: string | null | undefined): TemplateRendererKey {
  if (!templateId) return DEFAULT_RENDERER;
  return TEMPLATE_RENDERERS[templateId] ?? DEFAULT_RENDERER;
}
