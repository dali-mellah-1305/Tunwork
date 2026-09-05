import { apiClient } from "@/services/apiClient";
import type { CvTemplate, TemplateRecommendation } from "@/types/cvTemplate";

/** Catalogue complet (registre + overrides admin), trie par `display_order`.
 *
 * `includeId` garde affichable un modele desactive depuis que le CV en cours
 * d'edition l'a choisi (voir plan4.md §9.2).
 */
async function list(includeId?: string | null): Promise<CvTemplate[]> {
  const query = includeId ? `?include_id=${encodeURIComponent(includeId)}` : "";
  return apiClient.get<CvTemplate[]>(`/cv-templates${query}`);
}

/** Recommandation deterministe pour un CV donne, ou `null` si aucun signal fiable. */
async function recommendation(cvId: number): Promise<TemplateRecommendation | null> {
  return apiClient.get<TemplateRecommendation | null>(`/cv-templates/recommendation?cv_id=${cvId}`);
}

export const cvTemplatesService = {
  list,
  recommendation,
};
