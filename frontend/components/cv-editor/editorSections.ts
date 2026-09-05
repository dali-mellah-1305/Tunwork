import type { CvSectionKey } from "@/types/cv";

export type EditorSectionKey = "personal" | CvSectionKey | "template" | "review";

export interface EditorSectionMeta {
  key: EditorSectionKey;
  label: string;
}

/** "personal" est fixe en tete : les coordonnees ne sont ni reordonnables ni masquables. */
export const EDITOR_SECTIONS: EditorSectionMeta[] = [
  { key: "personal", label: "Informations personnelles" },
  { key: "summary", label: "Profil professionnel" },
  { key: "experiences", label: "Expériences" },
  { key: "education", label: "Formations" },
  { key: "skills", label: "Compétences" },
  { key: "languages", label: "Langues" },
  { key: "certifications", label: "Certifications" },
  { key: "projects", label: "Projets" },
  { key: "custom", label: "Autres sections" },
  { key: "template", label: "Modèle de CV" },
  { key: "review", label: "Aperçu final" },
];
