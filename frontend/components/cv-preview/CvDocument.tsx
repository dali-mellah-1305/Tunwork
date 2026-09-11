"use client";

import { forwardRef, useMemo, useRef, type CSSProperties, type ForwardedRef } from "react";
import type { Cv } from "@/types/cv";
import { PRESET_FONT_FAMILY_VAR } from "@/styles/fonts";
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
// 1pt = 1/72in, 1px de reference CSS = 1/96in (voir utils/pageDimensions.ts) :
// une valeur en points doit etre multipliee par 96/72 pour devenir des px.
// Avant ce correctif, `body_size_pt` etait ecrit tel quel dans une variable
// suffixee "Px" (10.5pt devenait litteralement "10.5px", ~25% trop petit) -
// et de toute facon aucun descendant ne consultait --cv-base-font-size en
// valeur relative, donc le reglage restait inerte cote rendu (voir
// sections/PreviewShared.module.css et PreviewHeader.module.css).
const PT_TO_PX = 96 / 72;
const LINE_HEIGHT_SCALE: Record<string, number> = { compact: 0.86, balanced: 1, airy: 1.14 };
const MARGIN_SCALE: Record<string, number> = { narrow: 0.7, normal: 1, wide: 1.3 };

/**
 * Nom de police brut (`design.font`/`.heading_font`) -> valeur CSS a poser
 * sur `--cv-body-font`/`--cv-heading-font`. Les polices des presets
 * (Inter, Playfair Display, ...) sont auto-hebergees via next/font/google
 * (voir styles/fonts.ts) : leur nom seul ne resoudrait a rien sans la
 * variable CSS que next/font a effectivement chargee. Arial/Georgia restent
 * des polices systeme assumees, absentes de cette table par construction -
 * elles retombent alors sur l'interpolation brute du nom, correcte pour une
 * police que le systeme d'exploitation fournit deja.
 */
function resolveFontFamily(name: string | null | undefined, whenUnset: string): string {
  if (!name) return whenUnset;
  const presetVar = PRESET_FONT_FAMILY_VAR[name];
  return presetVar ? `${presetVar}, var(--font-sans)` : `"${name}", var(--font-sans)`;
}

interface CvDocumentProps {
  cv: Cv;
  /**
   * Passe de rattrapage du moteur une-page (0 = rendu nominal). Pilote par la
   * boucle de correction du backend, qui compte les pages du fichier
   * REELLEMENT produit et recharge /cv/{id}/print?fitPass=N tant qu'il en
   * reste plus d'une (voir cv_export_service.py et fitLadder.ts). Jamais
   * utilise par l'apercu de l'editeur, qui rend toujours la passe nominale.
   */
  fitPass?: number;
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
export const CvDocument = forwardRef<HTMLDivElement, CvDocumentProps>(function CvDocument(
  { cv, fitPass = 0 },
  forwardedRef
) {
  const pageRef = useRef<HTMLDivElement | null>(null);
  // Independant du ref transmis par l'appelant (PreviewPane s'en sert pour
  // son propre ResizeObserver) : celui-ci doit rester utilisable normalement,
  // l'ajustement une-page a juste besoin de son propre acces au noeud DOM.
  //
  // `target_length` n'est PLUS transmis : la cible est inconditionnellement
  // une page A4, quel que soit le format du fichier importe et quel que soit
  // ce reglage (voir useFitToOnePage).
  useFitToOnePage(pageRef, fitPass, [cv, fitPass]);

  // `show_photo === false` masque la photo (ATS Canadien la masque de toute
  // facon a son propre niveau, quel que soit ce reglage - voir AtsLayout.tsx).
  // Absent/`null` : comportement historique inchange, la photo reste visible
  // si `cv.photo_url` existe (voir plan_modelcv.md M06 - ce reglage n'etait
  // jusqu'ici consulte par aucun layout Executive/Europass).
  const includePhoto = cv.design_settings.show_photo !== false;
  const headerData: PreviewHeaderData = useMemo(
    () => buildPreviewHeaderData(cv, { includePhoto }),
    [
      cv.first_name,
      cv.last_name,
      cv.headline,
      cv.photo_url,
      includePhoto,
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
  const baseFontSizePx =
    design.body_size_pt != null ? design.body_size_pt * PT_TO_PX : (FONT_SIZE_PX[design.font_size ?? ""] ?? 13);
  const densityGapPx =
    design.section_gap_px ??
    (design.density === "compact" ? 12 : design.density === "spacious" ? 26 : 18);

  const documentStyle = {
    "--cv-primary-color": design.primary_color || "var(--color-accent-strong)",
    "--cv-accent-color": design.accent_color || "var(--color-accent)",
    "--cv-text-color": design.text_color || "#1c1b17",
    // Variantes DERIVEES de la couleur de texte/accent choisie par le
    // candidat, pour les roles secondaires (sous-titre, meta, tag...) : avant
    // ce correctif, ces roles pointaient directement vers des tokens de
    // L'APPLICATION (--color-text-muted, --color-accent-soft...), si bien
    // qu'un preset "Noir & Blanc" ou "Bleu tech" affichait quand meme le vert
    // TunWork sur ses tags et ses libelles de section (voir plan_modelcv.md
    // M07). `color-mix` reste dans le theme du CV quelle que soit sa couleur.
    "--cv-text-muted-color": `color-mix(in srgb, ${design.text_color || "#1c1b17"} 70%, white)`,
    "--cv-text-subtle-color": `color-mix(in srgb, ${design.text_color || "#1c1b17"} 55%, white)`,
    "--cv-accent-soft-color": `color-mix(in srgb, ${design.accent_color || "var(--color-accent)"} 15%, white)`,
    "--cv-accent-border-color": `color-mix(in srgb, ${design.accent_color || "var(--color-accent)"} 45%, white)`,
    "--cv-body-font": resolveFontFamily(design.font, "var(--font-sans)"),
    "--cv-heading-font": resolveFontFamily(design.heading_font, "inherit"),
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
