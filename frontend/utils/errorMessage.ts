import { ApiError } from "@/types";

/** Message d'erreur generique a afficher a l'utilisateur, sans exposer de detail technique. */
export function genericErrorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Une erreur est survenue. Merci de réessayer.";
}
