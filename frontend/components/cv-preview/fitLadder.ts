/**
 * Echelle d'optimisation "une page A4", partagee par le hook de rendu
 * (`useFitToOnePage`) et ses tests.
 *
 * Principe (voir le brief §7/§8) : le moteur epuise les leviers du MOINS
 * couteux visuellement au PLUS couteux, et s'arrete des que le contenu tient.
 * L'ordre n'est pas cosmetique, il traduit une regle explicite : les marges
 * exterieures et la taille du texte sont les DERNIERS leviers, pas les
 * premiers.
 *
 *   0. structure       : mise en colonnes des sections a entrees courtes
 *                        (attribut `data-cv-fit-compact`, aucune perte
 *                        typographique - on exploite la largeur inutilisee)
 *   1. --cv-fit-space  : gaps INTERNES (entre sections, entre entrees, tags)
 *   2. --cv-fit-line   : interligne
 *   3. --cv-fit-font   : typographie secondaire
 *   4. --cv-fit-margin : marges EXTERIEURES de la page (leger, tardif)
 *   5. --cv-fit-zoom   : zoom global, ultime recours borne
 *
 * Avant ce decoupage, `--cv-fit-space` pilotait a la fois le padding de page
 * et les gaps internes : resserrer un CV dense d'un cran rongeait donc les
 * marges exterieures des le premier levier, a l'oppose de la regle ci-dessus.
 * Les marges ont desormais leur propre variable, leur propre plancher (le
 * plus haut de tous) et leur place en fin de chaine.
 */

/** Un levier = une variable CSS reduite pas a pas jusqu'a son plancher. */
export interface FitLever {
  /** Variable CSS posee sur `#cv-print-root`. */
  readonly variable: string;
  /** Decrement par iteration. */
  readonly step: number;
  /** Plancher nominal : celui d'un rendu normal (passe 0). */
  readonly floor: number;
  /**
   * Plancher absolu, jamais franchi meme apres toutes les passes de
   * rattrapage declenchees par la validation post-rendu (backend). C'est la
   * limite de lisibilite/respiration en dessous de laquelle on prefere
   * signaler un depassement plutot que rendre un CV illisible.
   */
  readonly hardFloor: number;
}

/**
 * Ordre d'application. Les planchers nominaux reprennent ceux valides
 * visuellement sur les CV de reference (cf. plan_modelcv.md) ; les planchers
 * durs ne servent qu'aux passes de rattrapage.
 *
 * `--cv-fit-margin` a le plancher nominal le plus haut (0.94, soit ~19mm au
 * lieu de 20mm) : les marges generales du CV de reference doivent etre
 * conservees "autant que possible", donc modifiees en dernier et tres
 * legerement.
 */
export const FIT_LEVERS: readonly FitLever[] = [
  { variable: "--cv-fit-space", step: 0.05, floor: 0.75, hardFloor: 0.62 },
  { variable: "--cv-fit-line", step: 0.02, floor: 0.9, hardFloor: 0.84 },
  { variable: "--cv-fit-font", step: 0.02, floor: 0.9, hardFloor: 0.84 },
  { variable: "--cv-fit-margin", step: 0.02, floor: 0.94, hardFloor: 0.86 },
];

/** Zoom global : dernier recours, seul levier capable de rendre le texte petit. */
export const ZOOM_VARIABLE = "--cv-fit-zoom";
export const ZOOM_FLOOR = 0.85;
export const ZOOM_HARD_FLOOR = 0.78;

/**
 * Nombre de passes de rattrapage au-dela du rendu nominal. La validation
 * post-rendu du backend (comptage reel des pages du PDF produit, voir
 * cv_export_service.py) recharge la page d'impression avec `?fitPass=N`
 * croissant tant que le fichier depasse une page.
 */
export const MAX_FIT_PASSES = 2;

/** Plancher effectif d'un levier a la passe `pass` (0 = rendu nominal). */
export function floorFor(lever: FitLever, pass: number): number {
  const ratio = Math.min(Math.max(pass, 0), MAX_FIT_PASSES) / MAX_FIT_PASSES;
  return +(lever.floor - (lever.floor - lever.hardFloor) * ratio).toFixed(4);
}

/** Plancher effectif du zoom a la passe `pass`. */
export function zoomFloorFor(pass: number): number {
  const ratio = Math.min(Math.max(pass, 0), MAX_FIT_PASSES) / MAX_FIT_PASSES;
  return +(ZOOM_FLOOR - (ZOOM_FLOOR - ZOOM_HARD_FLOOR) * ratio).toFixed(4);
}

/** Lit `?fitPass=N` (borne a [0, MAX_FIT_PASSES]) ; 0 si absent ou invalide. */
export function parseFitPass(value: string | null | undefined): number {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return 0;
  return Math.min(Math.max(Math.trunc(parsed), 0), MAX_FIT_PASSES);
}
