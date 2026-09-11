/**
 * Dimensions A4 partagees par l'apercu editeur (PreviewPane, indicateur de
 * pages) et l'export (useFitToOnePage) : une seule source pour la conversion
 * mm -> px, afin que les deux ne divergent jamais silencieusement.
 */
export const A4_WIDTH_MM = 210;
export const A4_HEIGHT_MM = 297;
export const PX_PER_MM = 96 / 25.4;
/** Largeur CSS de `#cv-print-root` (CvDocument.module.css : width: 210mm).
 * Miroir de `A4_WIDTH_PX` cote backend (cv_export_service.py), qui l'utilise
 * comme largeur de viewport du navigateur headless. */
export const PAGE_WIDTH_PX = A4_WIDTH_MM * PX_PER_MM;
export const PAGE_HEIGHT_PX = A4_HEIGHT_MM * PX_PER_MM;
