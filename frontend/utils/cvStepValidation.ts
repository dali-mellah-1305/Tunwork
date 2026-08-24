/**
 * Validation "peut-on avancer ?" du wizard CV, distincte de `cvValidation.ts`
 * (regles de champ, ex. format d'URL) : ici on decide quels champs sont
 * requis pour PROGRESSER dans le parcours guide. Rien dans le modele `Cv`
 * n'est requis cote donnees (CV brouillon) - ces regles sont une couche UX
 * volontairement plus stricte, pas une contrainte serveur.
 *
 * Seule l'etape "Informations personnelles" bloque la progression : les
 * autres etapes (experiences, formation, competences...) restent legitimement
 * optionnelles, un CV n'a pas a comporter chaque section pour etre valide.
 */
import { isValidEmail } from "@/utils/validation";
import type { Cv } from "@/types/cv";

export interface PersonalStepErrors {
  first_name?: string;
  last_name?: string;
  email?: string;
}

const REQUIRED_MESSAGE = "Ce champ est requis.";

export function getPersonalStepErrors(cv: Cv): PersonalStepErrors {
  const errors: PersonalStepErrors = {};

  if (!cv.first_name || !cv.first_name.trim()) {
    errors.first_name = REQUIRED_MESSAGE;
  }
  if (!cv.last_name || !cv.last_name.trim()) {
    errors.last_name = REQUIRED_MESSAGE;
  }
  if (!cv.email || !cv.email.trim()) {
    errors.email = REQUIRED_MESSAGE;
  } else if (!isValidEmail(cv.email)) {
    errors.email = "Adresse email invalide.";
  }

  return errors;
}

export function hasPersonalStepErrors(cv: Cv): boolean {
  return Object.keys(getPersonalStepErrors(cv)).length > 0;
}
