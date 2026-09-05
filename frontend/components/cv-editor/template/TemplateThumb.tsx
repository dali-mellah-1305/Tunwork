import type { ReactNode } from "react";
import type { CvTemplate } from "@/types/cvTemplate";
import styles from "./TemplateThumb.module.css";

const TEXT_BAR = "#c9c4b4";

interface TemplateThumbProps {
  template: CvTemplate;
}

function bodyLines(startY: number, count: number, x: number, fullWidth: number, key: string) {
  return Array.from({ length: count }, (_, row) => (
    <rect
      key={`${key}-${row}`}
      x={x}
      y={startY + row * 7}
      width={row % 2 === 0 ? fullWidth : fullWidth * 0.68}
      height="3.2"
      rx="1"
      fill={TEXT_BAR}
    />
  ));
}

/**
 * Vignette A4 schematique, dessinee en SVG a partir des metadonnees du
 * modele (aucune image statique : `frontend/public` est vide - voir
 * plan4.md §1.3). Chaque modele a donc toujours un apercu, meme sans preview
 * dediee. Les couleurs viennent de `preview_primary_color`/`preview_accent_color`
 * (extraites du preset cote serveur, pas le preset complet).
 */
export function TemplateThumb({ template }: TemplateThumbProps) {
  const { layout_type: layout, photo_allowed: photoAllowed, preview_primary_color: primary } = template;

  const photo = photoAllowed ? (
    <circle cx={layout === "two_column" ? 82 : 14} cy="12" r="6" fill={primary} opacity="0.55" />
  ) : null;

  let content: ReactNode;

  if (layout === "sidebar") {
    content = (
      <>
        <rect x="0" y="0" width="30" height="141" fill={primary} opacity="0.12" />
        <rect x="0" y="0" width="3" height="141" fill={primary} />
        <circle cx="15" cy="16" r="7" fill={primary} opacity={photoAllowed ? 0.55 : 0} />
        {bodyLines(30, 6, 7, 20, "side")}
        {bodyLines(10, 2, 34, 58, "head")}
        {bodyLines(30, 8, 34, 58, "main")}
      </>
    );
  } else if (layout === "two_column") {
    content = (
      <>
        {photo}
        {bodyLines(6, 2, 6, 66, "head")}
        <line x1="50" y1="26" x2="94" y2="26" stroke="#e4e0d4" strokeWidth="1" />
        {bodyLines(32, 8, 6, 38, "left")}
        {bodyLines(32, 8, 52, 38, "right")}
      </>
    );
  } else if (layout === "header_band") {
    content = (
      <>
        <rect x="0" y="0" width="100" height="24" fill={primary} opacity="0.14" />
        <rect x="0" y="0" width="100" height="3" fill={primary} />
        {photoAllowed ? <circle cx="14" cy="13" r="6" fill={primary} opacity="0.55" /> : null}
        {bodyLines(9, 2, photoAllowed ? 26 : 6, 60, "head")}
        {bodyLines(32, 9, 6, 88, "main")}
      </>
    );
  } else {
    content = (
      <>
        {photo}
        {bodyLines(6, 2, photoAllowed ? 26 : 6, 60, "head")}
        <line x1="6" y1="26" x2="94" y2="26" stroke="#e4e0d4" strokeWidth="1" />
        {bodyLines(32, 9, 6, 88, "main")}
      </>
    );
  }

  return (
    <svg
      className={styles.thumb}
      viewBox="0 0 100 141"
      role="img"
      aria-label={`Aperçu du modèle ${template.name}`}
      preserveAspectRatio="xMidYMid meet"
    >
      <rect x="0" y="0" width="100" height="141" fill="#ffffff" stroke="#e4e0d4" />
      {content}
    </svg>
  );
}
