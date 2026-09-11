/**
 * Quota de generations IA (voir 3_Essaies.md) : 3 essais / 24h glissantes,
 * par profil ET par appareil. Le frontend n'est jamais la source d'autorite
 * pour ces valeurs - elles viennent exclusivement de la reponse backend.
 */
export interface AiQuota {
  limit: number;
  remaining: number;
  /** ISO 8601, ou `null` si une generation reste immediatement possible. */
  next_available_at: string | null;
}
