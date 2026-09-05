/**
 * Dimensions A4 partagees par l'apercu editeur (PreviewPane, indicateur de
 * pages) et l'export (useFitToOnePage) : une seule source pour la conversion
 * mm -> px, afin que les deux ne divergent jamais silencieusement.
 */
export const A4_HEIGHT_MM = 297;
export const PX_PER_MM = 96 / 25.4;
export const PAGE_HEIGHT_PX = A4_HEIGHT_MM * PX_PER_MM;
