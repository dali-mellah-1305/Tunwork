"use client";

import { memo } from "react";
import { PreviewHeader } from "../sections/PreviewHeader";
import { renderCvSection, visibleSectionOrder } from "./sectionRenderer";
import type { CvLayoutProps } from "./types";
import styles from "./AtsLayout.module.css";

/**
 * Famille "Canadien ATS" : une colonne, aucun element graphique, texte
 * integralement selectionnable. `photo_url` est ignore ici quel que soit
 * `cv.photo_url` ou `design_settings.show_photo` - la photo n'est jamais
 * supprimee de la base, seulement absente de CE rendu (voir plan4.md §12).
 * Pas d'icone de contact (aucune n'existe dans `PreviewHeader`), pas de
 * barre de niveau (`PreviewSkills` rend des libelles texte), pas de tableau
 * HTML : ces regles sont deja satisfaites par les composants `Preview*`
 * reutilises tels quels.
 *
 * L'ordre suit `sections_order` (comme Europass/Executive), au lieu d'un
 * ordre canonique fige : un ordre non conventionnel n'est pas en soi un
 * risque d'extraction demontre (voir plan_modelcv.md M24/§13.3 - "formation
 * avant experience autorisee pour un etudiant, titres standard conserves"),
 * et verrouiller l'ordre empechait precisement la priorite etudiante
 * (formation/projets avant experiences) sur les seuls modeles compacts
 * penses pour ce profil (ats_canadian_minimal). Les sections restent
 * masquables via `hidden_sections`, independamment de ce choix d'ordre.
 */
export const AtsLayout = memo(function AtsLayout({ cv, headerData }: CvLayoutProps) {
  const orderedKeys = visibleSectionOrder(cv);

  return (
    <div className={styles.root}>
      <PreviewHeader data={{ ...headerData, photo_url: null }} />
      {orderedKeys.map((key) => renderCvSection(key, cv))}
    </div>
  );
});
