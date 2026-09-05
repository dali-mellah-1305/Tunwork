"use client";

import { memo } from "react";
import type { CvSectionKey } from "@/types/cv";
import { PreviewHeader } from "../sections/PreviewHeader";
import { renderCvSection } from "./sectionRenderer";
import type { CvLayoutProps } from "./types";
import styles from "./AtsLayout.module.css";

// Ordre fixe, independant de `cv.sections_order` : un ordre non conventionnel
// (ex. competences avant experiences) peut degrader la lecture automatique
// par certains ATS - voir plan4.md §7.1 et §13. Les sections restent
// masquables via `hidden_sections` : une section cachee reste une decision
// du candidat, pas une question de compatibilite ATS.
const ATS_CANONICAL_ORDER: CvSectionKey[] = [
  "summary",
  "experiences",
  "education",
  "skills",
  "languages",
  "certifications",
  "projects",
  "custom",
];

/**
 * Famille "Canadien ATS" : une colonne, aucun element graphique, texte
 * integralement selectionnable. `photo_url` est ignore ici quel que soit
 * `cv.photo_url` ou `design_settings.show_photo` - la photo n'est jamais
 * supprimee de la base, seulement absente de CE rendu (voir plan4.md §12).
 * Pas d'icone de contact (aucune n'existe dans `PreviewHeader`), pas de
 * barre de niveau (`PreviewSkills` rend des libelles texte), pas de tableau
 * HTML : ces regles sont deja satisfaites par les composants `Preview*`
 * reutilises tels quels.
 */
export const AtsLayout = memo(function AtsLayout({ cv, headerData }: CvLayoutProps) {
  const orderedKeys = ATS_CANONICAL_ORDER.filter((key) => !cv.hidden_sections.includes(key));

  return (
    <div className={styles.root}>
      <PreviewHeader data={{ ...headerData, photo_url: null }} />
      {orderedKeys.map((key) => renderCvSection(key, cv))}
    </div>
  );
});
