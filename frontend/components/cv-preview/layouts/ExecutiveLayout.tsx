"use client";

import { memo } from "react";
import type { CvSectionKey } from "@/types/cv";
import { PreviewHeader } from "../sections/PreviewHeader";
import { renderCvSection, visibleSectionOrder } from "./sectionRenderer";
import type { CvLayoutProps } from "./types";
import styles from "./ExecutiveLayout.module.css";

// Contenu court, place en colonne laterale quand le modele en comporte une ;
// le reste (contenu long) reste dans la colonne principale. L'ordre choisi
// par le candidat (`sections_order`) est preserve AU SEIN de chaque colonne.
const SIDEBAR_SECTIONS = new Set<CvSectionKey>(["skills", "languages", "certifications"]);

/**
 * Famille "Exécutif" : colonne laterale ou deux colonnes equilibrees, frise
 * chronologique optionnelle, photo si presente. `design_settings.layout`
 * reste ajustable apres le choix du modele (D4 de plan4.md : un modele pose
 * un preset, il ne verrouille pas) - "single"/"header_band" choisis
 * manuellement retombent sur un flux une colonne plutot que de casser le rendu.
 */
export const ExecutiveLayout = memo(function ExecutiveLayout({ cv, headerData }: CvLayoutProps) {
  const layout = cv.design_settings.layout ?? "sidebar";
  const isSplit = layout === "two_column" || layout === "sidebar";
  const orderedKeys = visibleSectionOrder(cv);
  const showTimeline = isSplit && cv.design_settings.show_timeline === true;

  function renderKey(key: CvSectionKey) {
    if (key === "experiences" && showTimeline) {
      return (
        <div key={key} className={styles.timeline}>
          {renderCvSection(key, cv)}
        </div>
      );
    }
    return renderCvSection(key, cv);
  }

  if (!isSplit) {
    return (
      <div className={styles.root}>
        <PreviewHeader data={headerData} />
        {orderedKeys.map(renderKey)}
      </div>
    );
  }

  const mainKeys = orderedKeys.filter((key) => !SIDEBAR_SECTIONS.has(key));
  const sidebarKeys = orderedKeys.filter((key) => SIDEBAR_SECTIONS.has(key));
  const modeClass = layout === "sidebar" ? styles.sidebarMode : styles.twoColumnMode;
  const columnsClassName = [styles.columns, sidebarKeys.length === 0 ? styles.noSidebar : ""]
    .filter(Boolean)
    .join(" ");

  return (
    <div className={[styles.root, modeClass].join(" ")}>
      <PreviewHeader data={headerData} />
      <div className={columnsClassName}>
        <div className={styles.main}>{mainKeys.map(renderKey)}</div>
        {sidebarKeys.length > 0 ? <aside className={styles.sidebar}>{sidebarKeys.map(renderKey)}</aside> : null}
      </div>
    </div>
  );
});
