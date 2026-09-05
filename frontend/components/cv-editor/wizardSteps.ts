import type { Cv } from "@/types/cv";
import type { EditorSectionKey } from "./editorSections";

export interface WizardStep {
  id: EditorSectionKey;
  label: string;
  /**
   * Purement informatif (coche dans le stepper) : determine ou reprendre un
   * CV deja partiellement rempli. Ne bloque jamais la progression - toutes
   * ces sections restent legitimement optionnelles (ex. un CV sans
   * certifications est parfaitement valide).
   */
  isComplete: (cv: Cv) => boolean;
}

/**
 * Parcours guide (Precedent/Suivant). Sous-ensemble ordonne de
 * `EDITOR_SECTIONS` : "review" est toujours la derniere etape. Les 4 boutons
 * d'amelioration IA (voir `AiImprovementHub`) sont des outils a la demande,
 * accessibles depuis l'`ActionBar` uniquement sur cette derniere etape -
 * ils n'en font pas partie.
 */
export const WIZARD_STEPS: WizardStep[] = [
  {
    id: "personal",
    label: "Informations personnelles",
    isComplete: (cv) => Boolean(cv.first_name?.trim() && cv.last_name?.trim() && cv.email?.trim()),
  },
  {
    id: "summary",
    label: "Profil professionnel",
    isComplete: (cv) => Boolean(cv.professional_summary && cv.professional_summary.trim().length >= 40),
  },
  { id: "experiences", label: "Expériences", isComplete: (cv) => cv.experiences.length > 0 },
  { id: "education", label: "Formation", isComplete: (cv) => cv.education_entries.length > 0 },
  { id: "skills", label: "Compétences", isComplete: (cv) => cv.skills.length >= 3 },
  { id: "languages", label: "Langues", isComplete: (cv) => cv.languages.length > 0 },
  { id: "certifications", label: "Certifications", isComplete: (cv) => cv.certifications.length > 0 },
  { id: "projects", label: "Projets", isComplete: (cv) => cv.projects.length > 0 },
  { id: "custom", label: "Autres sections", isComplete: (cv) => cv.custom_sections.length > 0 },
  // Toujours "complete" : `template_id` porte un defaut (voir DEFAULT_TEMPLATE_ID,
  // types/cv.ts), un CV n'a donc jamais d'etape "modele" reellement vide. La
  // coche du stepper reste informative ; le blocage reel de la generation
  // vit dans CvReviewPanel (etape "Apercu final"), pas ici.
  { id: "template", label: "Modèle de CV", isComplete: (cv) => Boolean(cv.template_id) },
  { id: "review", label: "Aperçu final", isComplete: () => true },
];

export function wizardStepIndex(stepId: EditorSectionKey): number {
  return WIZARD_STEPS.findIndex((step) => step.id === stepId);
}
