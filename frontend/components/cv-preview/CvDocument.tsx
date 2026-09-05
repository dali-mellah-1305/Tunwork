"use client";

import { forwardRef, useMemo, useRef, type CSSProperties, type ForwardedRef } from "react";
import type { Cv } from "@/types/cv";
import { TEMPLATE_LAYOUTS, resolveRenderer } from "./layouts";
import { buildPreviewHeaderData, type PreviewHeaderData } from "./sections/PreviewHeader";
import { useFitToOnePage } from "./useFitToOnePage";
import styles from "./CvDocument.module.css";

function setForwardedRef(forwarded: ForwardedRef<HTMLDivElement>, node: HTMLDivElement | null): void {
  if (typeof forwarded === "function") {
    forwarded(node);
  } else if (forwarded) {
    forwarded.current = node;
  }
}

// `font_size` (bascule grossiere sm/md/lg) et `body_size_pt` (reglage fin en
// points, voir cv_style_catalog.py::DENSITY_CONTROLS) pilotent la meme
// grandeur : `body_size_pt`, plus precis, l'emporte quand il est fourni.
const FONT_SIZE_PX: Record<string, number> = { sm: 13 * 0.93, lg: 13 * 1.08 };
const LINE_HEIGHT_SCALE: Record<string, number> = { compact: 0.86, balanced: 1, airy: 1.14 };
const MARGIN_SCALE: Record<string, number> = { narrow: 0.7, normal: 1, wide: 1.3 };

interface CvDocumentProps {
  cv: Cv;
}

/**
 * Document A4 rendu en flux continu (pas de decoupage DOM par page - trop
 * complexe pour la valeur ajoutee, cf decision d'architecture). Les lignes
 * de repere de page sont dessinees en arriere-plan tous les 297mm (repere
 * utile en cours d'edition), mais `useFitToOnePage` reduit activement
 * espacements/polices/zoom pour que le contenu tienne toujours dans la
 * premiere : en usage normal, il n'y a donc jamais de deuxieme page a
 * eviter. `break-inside: avoid` sur chaque section/entree complete ce
 * mecanisme en evitant les coupures disgracieuses au milieu d'un bloc.
 *
 * DISPATCHER du modele choisi (bibliotheque de gabarits, voir plan4.md §7) :
 * ce composant ne rend plus lui-meme la structure du CV, il delegue au
 * layout (`TEMPLATE_LAYOUTS`) correspondant a `cv.template_id`, seul point
 * de decision de toute l'application (pas de `if template === ...`
 * disperse). `id="cv-print-root"`, le ref transmis et `useFitToOnePage`
 * restent ICI, inchanges : l'export Playwright (cv_export_service.py) et le
 * `ResizeObserver` de `PreviewPane` continuent de fonctionner sans
 * modification, quel que soit le modele affiche.
 */
export const CvDocument = forwardRef<HTMLDivElement, CvDocumentProps>(function CvDocument({ cv }, forwardedRef) {
  const pageRef = useRef<HTMLDivElement | null>(null);
  // Independant du ref transmis par l'appelant (PreviewPane s'en sert pour
  // son propre ResizeObserver) : celui-ci doit rester utilisable normalement,
  // l'ajustement une-page a juste besoin de son propre acces au noeud DOM.
  useFitToOnePage(pageRef, [cv]);

  const headerData: PreviewHeaderData = useMemo(
    () => buildPreviewHeaderData(cv),
    [
      cv.first_name,
      cv.last_name,
      cv.headline,
      cv.photo_url,
      cv.email,
      cv.phone,
      cv.address,
      cv.city,
      cv.postal_code,
      cv.region,
      cv.country,
      cv.birth_date,
      cv.age,
      cv.driving_license,
      cv.nationality,
      cv.visible_optional_fields,
      cv.target_job_title,
      cv.website_url,
      cv.portfolio_url,
      cv.linkedin_url,
      cv.github_url,
      cv.other_links,
    ]
  );

  const design = cv.design_settings;
  const baseFontSizePx = design.body_size_pt ?? FONT_SIZE_PX[design.font_size ?? ""] ?? 13;
  const densityGapPx =
    design.section_gap_px ??
    (design.density === "compact" ? 12 : design.density === "spacious" ? 26 : 18);

  const documentStyle = {
    "--cv-primary-color": design.primary_color || "var(--color-accent-strong)",
    "--cv-accent-color": design.accent_color || "var(--color-accent)",
    "--cv-text-color": design.text_color || "#1c1b17",
    "--cv-body-font": design.font ? `"${design.font}", var(--font-sans)` : "var(--font-sans)",
    "--cv-heading-font": design.heading_font ? `"${design.heading_font}", var(--font-sans)` : "inherit",
    "--cv-base-font-size": `${baseFontSizePx}px`,
    "--cv-density-gap": `${densityGapPx}px`,
    "--cv-line-height-scale": String(LINE_HEIGHT_SCALE[design.line_height ?? "balanced"] ?? 1),
    "--cv-margin-scale": String(MARGIN_SCALE[design.margins ?? "normal"] ?? 1),
    "--cv-section-divider-width": design.show_section_dividers === false ? "0px" : "1.5px",
  } as CSSProperties;

  const Layout = TEMPLATE_LAYOUTS[resolveRenderer(cv.template_id)];

  return (
    <div
      ref={(node) => {
        pageRef.current = node;
        setForwardedRef(forwardedRef, node);
      }}
      id="cv-print-root"
      className={styles.page}
      style={documentStyle}
    >
      <Layout cv={cv} headerData={headerData} />
    </div>
  );
});
