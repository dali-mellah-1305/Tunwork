import type { AiQuota } from "@/types/cvQuota";

/**
 * Message affiche apres chaque generation IA autorisee (voir 3_Essaies.md
 * section 11). `quota.remaining` vient exclusivement du backend - jamais un
 * compteur decremente dans le navigateur.
 */
export function quotaToastMessage(quota: AiQuota): string {
  if (quota.remaining > 1) {
    return `CV généré avec succès. Il vous reste ${quota.remaining} générations disponibles dans les prochaines 24 heures.`;
  }
  if (quota.remaining === 1) {
    return "CV généré avec succès. Il vous reste 1 génération disponible dans les prochaines 24 heures.";
  }
  return `CV généré avec succès. Vous avez utilisé vos ${quota.limit} générations disponibles.`;
}
