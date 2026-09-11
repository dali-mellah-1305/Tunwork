/**
 * Identifiant d'une action de generation IA (voir 3_Essaies.md section G).
 * Envoye en en-tete `X-Generation-Id` pour qu'un seul clic candidat
 * declenchant plusieurs requetes backend (ex. QuickImprovePanel : Contenu +
 * Forme en parallele) ne consomme qu'un seul essai de quota.
 *
 * Meme motif que `utils/cvClientId.ts` (id client stable, jamais l'id serveur).
 */
export function newGenerationId(): string {
  return crypto.randomUUID();
}
