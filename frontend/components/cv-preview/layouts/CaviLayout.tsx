"use client";

import { memo, type CSSProperties } from "react";
import { PreviewHeader } from "../sections/PreviewHeader";
import { renderCvSection, visibleSectionOrder } from "./sectionRenderer";
import type { CvLayoutProps } from "./types";
import styles from "./CaviLayout.module.css";

/** Cavi's eight compositions adapted to the complete native data model.
 * Shared sections retain optional fields, links, custom sections and date precision.
 * Preview, thumbnails and the authenticated PDF print route use this same renderer.
 */
export const CaviLayout = memo(function CaviLayout({ cv, headerData }: CvLayoutProps) {
  const variant = cv.template_id.replace(/^cavi_/, "");
  const keys = visibleSectionOrder(cv);
  const split = cv.design_settings.layout
    ? ["two_column", "sidebar"].includes(cv.design_settings.layout)
    : ["creative", "nordic", "minimalist", "compact_pro"].includes(variant);
  const side = new Set(["skills", "languages", "certifications", "custom"]);
  const mainKeys = split ? keys.filter((key) => !side.has(key)) : keys;
  const sideKeys = split ? keys.filter((key) => side.has(key)) : [];
  return (
    <div className={`${styles.root} ${styles[variant] ?? ""}`} data-cavi-template={variant}>
      <div className={styles.header} style={variant === "tech_dark" ? { "--cv-accent-color": `color-mix(in srgb, ${cv.design_settings.accent_color || "#38bdf8"} 35%, white)` } as CSSProperties : undefined}>
        <PreviewHeader data={variant === "ats" ? { ...headerData, photo_url: null } : headerData} />
      </div>
      <div className={split ? styles.columns : undefined}>
        <div className={styles.main}>{mainKeys.map((key) => renderCvSection(key, cv))}</div>
        {sideKeys.length > 0 && <div className={styles.aside}>{sideKeys.map((key) => renderCvSection(key, cv))}</div>}
      </div>
    </div>
  );
});
