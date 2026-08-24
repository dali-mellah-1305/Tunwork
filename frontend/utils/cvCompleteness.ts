import type { Cv } from "@/types/cv";

/**
 * Liste des informations importantes manquantes, en langage utilisateur.
 * Partagee par `CompletenessWidget` (n'affiche que la premiere) et
 * `CvReviewPanel` (les affiche toutes avant confirmation) pour ne pas
 * dupliquer la meme logique a deux endroits.
 */
export function getMissingHighlights(cv: Cv): string[] {
  const items: string[] = [];

  if (!(cv.first_name && cv.last_name && cv.email && cv.phone)) {
    items.push("Vos coordonnées de contact sont incomplètes (nom, email ou téléphone).");
  }
  if (!cv.headline) {
    items.push("Aucun titre professionnel renseigné.");
  }
  if (!cv.professional_summary) {
    items.push("Aucun profil professionnel renseigné.");
  }
  if (cv.experiences.length === 0) {
    items.push("Aucune expérience professionnelle renseignée.");
  }
  if (cv.education_entries.length === 0) {
    items.push("Aucune formation renseignée.");
  }
  if (cv.skills.length < 3) {
    items.push("Moins de 3 compétences renseignées.");
  }
  if (cv.languages.length === 0) {
    items.push("Aucune langue renseignée.");
  }

  return items;
}
