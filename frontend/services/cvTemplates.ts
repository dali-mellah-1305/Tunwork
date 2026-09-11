import { apiClient } from "@/services/apiClient";
import type { CvTemplate, TemplateAudienceGroup, TemplateRecommendation } from "@/types/cvTemplate";

/**
 * Complete les champs de classification par public absents de la reponse.
 *
 * `audiences` / `audience_labels` / `audience_groups` ont ete ajoutes au
 * catalogue apres coup : un serveur plus ancien que le client (backend pas
 * encore redemarre en developpement, deploiement echelonne en production)
 * renvoie des modeles sans ces cles. Les types les declarent obligatoires
 * parce qu'ils le sont dans le contrat courant - c'est ICI, a la frontiere
 * reseau, que l'ecart doit etre absorbe, une seule fois, plutot que dans
 * chaque composant qui lit un tableau de publics.
 *
 * Consequence assumee : sans ces donnees, le modele n'apparait dans aucune
 * categorie. C'est le bon comportement de repli, puisque l'interface masque
 * alors aussi le filtre par categorie (voir TemplateStep).
 */
type AudienceFields = "audiences" | "audience_labels" | "audience_groups";

/** Ce que le reseau peut REELLEMENT renvoyer : le contrat courant, dont les
 * champs de classification sont facultatifs tant qu'un serveur anterieur
 * peut repondre. */
type RawCvTemplate = Omit<CvTemplate, AudienceFields> & Partial<Pick<CvTemplate, AudienceFields>>;

function withAudiences(template: RawCvTemplate): CvTemplate {
  return {
    ...template,
    audiences: template.audiences ?? [],
    audience_labels: template.audience_labels ?? [],
    audience_groups: template.audience_groups ?? [],
  };
}

/** Catalogue complet (registre + overrides admin), trie par `display_order`.
 *
 * `includeId` garde affichable un modele desactive depuis que le CV en cours
 * d'edition l'a choisi (voir plan4.md §9.2).
 */
async function list(includeId?: string | null): Promise<CvTemplate[]> {
  const query = includeId ? `?include_id=${encodeURIComponent(includeId)}` : "";
  const templates = await apiClient.get<RawCvTemplate[]>(`/cv-templates${query}`);
  return templates.map(withAudiences);
}

/** Recommandation deterministe pour un CV donne, ou `null` si aucun signal fiable. */
async function recommendation(cvId: number): Promise<TemplateRecommendation | null> {
  const result = await apiClient.get<{ template: RawCvTemplate; reason: string } | null>(
    `/cv-templates/recommendation?cv_id=${cvId}`
  );
  return result ? { ...result, template: withAudiences(result.template) } : null;
}

/** Categories de profil servant de filtre principal a la bibliotheque.
 *
 * Servies par l'API et non codees en dur : ajouter une categorie reste une
 * modification de `AUDIENCE_GROUPS` cote serveur.
 */
async function audienceGroups(): Promise<TemplateAudienceGroup[]> {
  return apiClient.get<TemplateAudienceGroup[]>("/cv-templates/audience-groups");
}

export const cvTemplatesService = {
  list,
  recommendation,
  audienceGroups,
};
