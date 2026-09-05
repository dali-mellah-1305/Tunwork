"use client";

import { memo } from "react";
import { PreviewHeader } from "../sections/PreviewHeader";
import { renderCvSection, visibleSectionOrder } from "./sectionRenderer";
import type { CvLayoutProps } from "./types";
import styles from "./EuropassLayout.module.css";

/**
 * Famille "Europass / style européen" : structure inspiree du standard
 * Europass, en une colonne - le rendu le plus proche du flux historique de
 * l'application (voir DEFAULT_TEMPLATE_ID cote backend, plan4.md §9.4).
 * `header_band` ajoute un bandeau d'en-tete teinte. Aucune revendication de
 * conformite officielle Europass (voir plan4.md §15) : la denomination
 * reste "Europass / style européen" partout dans l'interface.
 */
export const EuropassLayout = memo(function EuropassLayout({ cv, headerData }: CvLayoutProps) {
  const isBanded = cv.design_settings.layout === "header_band";
  const orderedKeys = visibleSectionOrder(cv);

  return (
    <div className={styles.root}>
      <div className={isBanded ? styles.band : undefined}>
        <PreviewHeader data={headerData} />
      </div>
      {orderedKeys.map((key) => renderCvSection(key, cv))}
    </div>
  );
});
