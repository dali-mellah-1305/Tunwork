/**
 * Budget partage pour les descriptions d'experience/formation/projet : viser
 * un texte qui tient dans DESCRIPTION_LINE_LIMIT lignes visibles, quel que
 * soit le modele selectionne.
 *
 * L'estimation (largeur de colonne moyenne x taille de police x ratio de
 * largeur de caractere) n'est pas une mesure pixel-exacte - elle sert a
 * empecher la SAISIE de grandir au-dela de ~2 lignes dans le cas courant.
 * Le rendu final est, lui, garanti INCONDITIONNELLEMENT par un
 * `-webkit-line-clamp: 2` sur `.entryDescription`
 * (PreviewShared.module.css), partage par l'apercu et les exports PDF/PNG/
 * JPEG (memes composants, voir CvDocument.tsx) : le clamp CSS n'est donc un
 * filet de securite que pour du contenu deja enregistre avant cette limite
 * (import, ancien CV) et ne devrait jamais se declencher pour une saisie
 * nouvelle, bornee par DESCRIPTION_CHAR_LIMIT ci-dessous. Le DOCX (rendu
 * separe, sans CSS) applique la meme regle par troncature explicite - voir
 * `_clamp_description` dans cv_export_service.py.
 */
export const DESCRIPTION_LINE_LIMIT = 2;

/**
 * Caracteres max pour tenir en DESCRIPTION_LINE_LIMIT lignes. Base sur une
 * colonne "moyenne" (~145mm, entre les 174mm d'un template une colonne et les
 * ~114mm de la colonne principale des templates Executif a barre laterale),
 * une police secondaire de ~12.5px et un ratio de largeur moyen de caractere
 * de 0.5 - la meme famille d'estimation que cote DOCX
 * (_DOCX_AVG_CHAR_WIDTH_RATIO). Volontairement un peu large plutot que le pire
 * cas exact : le clamp CSS absorbe le residu pour les templates les plus
 * etroits sans jamais empecher une saisie raisonnable dans les autres.
 */
export const DESCRIPTION_CHAR_LIMIT = 200;

const AVERAGE_CHARS_PER_LINE = Math.round(DESCRIPTION_CHAR_LIMIT / DESCRIPTION_LINE_LIMIT);

/**
 * Nombre de lignes estime pour `text` a la largeur de colonne "moyenne"
 * decrite ci-dessus. Purement indicatif (utilise pour le compteur affiche
 * pendant la saisie) - jamais la source de verite du rendu final.
 */
export function estimateLineCount(text: string): number {
  if (!text) return 0;
  return text
    .split("\n")
    .reduce((total, paragraph) => total + Math.max(1, Math.ceil(paragraph.length / AVERAGE_CHARS_PER_LINE)), 0);
}

/** Texte d'aide affiche sous le champ : longueur + estimation de lignes. */
export function describeLengthHint(text: string): string {
  const lines = estimateLineCount(text);
  return `${text.length} / ${DESCRIPTION_CHAR_LIMIT} caractères · ~${lines} ligne${lines > 1 ? "s" : ""} sur ${DESCRIPTION_LINE_LIMIT} max`;
}

/** true si le texte deja enregistre depasse l'estimation de lignes (contenu legacy/importe, avant cette limite). */
export function exceedsLineLimit(text: string): boolean {
  return estimateLineCount(text) > DESCRIPTION_LINE_LIMIT;
}
