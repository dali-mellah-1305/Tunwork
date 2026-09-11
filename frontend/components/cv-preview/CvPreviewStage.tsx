"use client";

import {
  Component,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ErrorInfo,
  type ReactNode,
} from "react";
import { Alert } from "@/components/ui/Alert";
import { PAGE_HEIGHT_PX, PAGE_WIDTH_PX } from "@/utils/pageDimensions";
import styles from "./CvPreviewStage.module.css";

// Le zoom d'ajustement doit etre calcule avant la peinture, sinon la feuille
// apparait a 100% puis saute a l'echelle ajustee. `useLayoutEffect` n'existe
// pas au rendu serveur (Next.js pre-rend aussi les composants client) : on
// retombe alors sur `useEffect`, sans consequence puisque rien n'est peint.
const useIsomorphicLayoutEffect = typeof window !== "undefined" ? useLayoutEffect : useEffect;

const ZOOM_MIN = 0.25;
const ZOOM_MAX = 1.5;
const ZOOM_STEP = 0.1;
// Marge laissee autour de la feuille quand on calcule l'echelle d'ajustement,
// pour que l'ombre portee ne soit pas collee aux bords du cadre.
const FIT_PADDING_PX = 32;

/** Zoom "ajuster a la largeur" : la feuille occupe la largeur disponible,
 * sans jamais depasser 100% (agrandir un A4 au-dela de sa taille reelle
 * degraderait la fidelite de l'apercu au lieu de l'ameliorer).
 *
 * Volontairement SANS plancher a `ZOOM_MIN` : sur une tres petite largeur,
 * montrer la page entiere prime sur un pourcentage juge "confortable" - le
 * plancher manuel ne s'applique qu'aux clics +/- (voir plan_modelcv.md §9.2).
 */
function fitWidthZoomFor(viewportWidth: number): number {
  if (viewportWidth <= 0) return 1;
  const raw = (viewportWidth - FIT_PADDING_PX) / PAGE_WIDTH_PX;
  return Math.min(1, +raw.toFixed(3));
}

/** Zoom "page entiere" : la feuille tient integralement, largeur ET hauteur,
 * dans l'espace visible - `hauteur_utile / hauteur_A4` de plan_modelcv.md
 * §9.2, avec la hauteur REELLE mesuree de la feuille (`sheetHeightPx`) plutot
 * qu'une constante d'une page : sans pagination partagee (voir §9.4), un CV
 * long reste une seule feuille continue, potentiellement plus haute qu'un A4.
 */
function fitPageZoomFor(viewportWidth: number, viewportHeight: number, sheetHeightPx: number): number {
  if (viewportWidth <= 0 || viewportHeight <= 0 || sheetHeightPx <= 0) return 1;
  const widthRatio = (viewportWidth - FIT_PADDING_PX) / PAGE_WIDTH_PX;
  const heightRatio = (viewportHeight - FIT_PADDING_PX) / sheetHeightPx;
  return Math.min(1, +widthRatio.toFixed(3), +heightRatio.toFixed(3));
}

/**
 * Dimensions du "content box" d'un element (padding exclu), pour mesurer
 * `.viewport` de la meme facon que `ResizeObserver` le fait nativement via
 * `entries[0].contentRect` : sans ceci, la mesure synchrone initiale
 * (`clientWidth`, padding INCLUS) et les mesures suivantes du
 * ResizeObserver differaient de la largeur totale du padding horizontal de
 * `.viewport` (32px - voir plan_modelcv.md, decouverte #10), ce qui pouvait
 * legerement decaler le zoom d'ajustement au premier redimensionnement.
 */
function measureContentBox(node: HTMLElement): { width: number; height: number } {
  const style = getComputedStyle(node);
  const paddingX = parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
  const paddingY = parseFloat(style.paddingTop) + parseFloat(style.paddingBottom);
  return {
    width: node.clientWidth - (Number.isNaN(paddingX) ? 0 : paddingX),
    height: node.clientHeight - (Number.isNaN(paddingY) ? 0 : paddingY),
  };
}

interface StageErrorBoundaryProps {
  children: ReactNode;
}

/**
 * Une donnee inattendue dans une section (date malformee, lien casse...) ne
 * doit jamais transformer l'apercu en page blanche : l'erreur est confinee
 * ici et remplacee par un message actionnable - "ne jamais afficher une page
 * blanche ou un composant casse".
 */
class StageErrorBoundary extends Component<StageErrorBoundaryProps, { hasError: boolean }> {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    // eslint-disable-next-line no-console
    console.error("Erreur de rendu de l'aperçu du CV", error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className={styles.renderError}>
          <Alert variant="error">
            Ce modèle n&apos;a pas pu être affiché. Vos informations sont intactes — essayez un autre modèle ou
            rechargez la page.
          </Alert>
        </div>
      );
    }
    return this.props.children;
  }
}

interface CvPreviewStageProps {
  /** Le document a mettre en scene, typiquement `<CvDocument cv={...} />`. */
  children: ReactNode;
  /** Coin gauche de la barre superieure (nom du modele, statut...). */
  label?: ReactNode;
  /** Coin droit de la barre superieure, apres les controles de zoom. */
  actions?: ReactNode;
  /** Remplace le document par un etat de chargement, barre de controles comprise. */
  isLoading?: boolean;
  /** Message d'erreur affiche a la place du document (chargement du modele...). */
  error?: ReactNode;
  /** Bouton plein ecran (masque automatiquement si le navigateur ne le gere pas). */
  allowFullscreen?: boolean;
  /** Hauteur maximale de la zone de defilement ; par defaut la scene s'etire. */
  maxHeight?: number | string;
  /** Reessayer le chargement ayant produit `error`. Affiche un bouton dedie si fourni. */
  onRetry?: () => void;
  /** Identifie le document affiche (ex. template id). Un changement remonte
   * la limite d'erreur : un rendu casse sur un modele ne doit pas rester
   * fige apres passage a un autre modele (voir plan_modelcv.md M25). */
  documentKey?: string | number;
}

/**
 * Mise en scene A4 partagee par l'apercu d'un modele (bibliotheque) et
 * l'apercu final (etape de revue) : meme cadre, memes controles, donc la
 * meme lecture du document a chaque etape du parcours.
 *
 * Trois points de conception non negociables :
 *
 * 1. Le facteur d'echelle est applique en `transform: scale`, PUREMENT
 *    visuel : la mise en page interne du CV (colonnes, marges, corps de
 *    texte) reste celle de l'export, elle n'est jamais recalculee pour
 *    l'ecran. Reduire la largeur du document a la place ecraserait les
 *    colonnes et donnerait un apercu infidele.
 * 2. Un conteneur "sizer" reprend les dimensions APRES mise a l'echelle : un
 *    `transform` seul ne change pas la place occupee dans le flux, ce qui
 *    laissait auparavant un grand vide sous le document reduit.
 * 3. La feuille A4 (`min-height: 297mm`) est le conteneur DERRIERE le
 *    document, jamais le document lui-meme : `useFitToOnePage` mesure le
 *    `scrollHeight` de `#cv-print-root` pour decider s'il faut condenser le
 *    CV, une hauteur minimale posee sur ce noeud lui ferait croire a un
 *    debordement permanent et reduirait les polices a l'infini.
 */
export function CvPreviewStage({
  children,
  label,
  actions,
  isLoading = false,
  error,
  allowFullscreen = false,
  maxHeight,
  onRetry,
  documentKey,
}: CvPreviewStageProps) {
  const rootRef = useRef<HTMLDivElement>(null);
  const viewportRef = useRef<HTMLDivElement>(null);
  const sheetRef = useRef<HTMLDivElement>(null);

  // `null` = suivre le mode d'ajustement actif (defaut, et etat retabli par
  // "Ajuster"/"Page entière"). Un nombre = zoom choisi explicitement au clic
  // +/-, qui ne doit plus bouger quand la fenetre est redimensionnee.
  const [manualZoom, setManualZoom] = useState<number | null>(null);
  // Lequel des deux calculs d'ajustement s'applique tant que `manualZoom` est
  // `null` (voir plan_modelcv.md §9.2 : "ajuster a la largeur" vs "page entiere").
  const [fitMode, setFitMode] = useState<"width" | "page">("width");
  const [viewportSize, setViewportSize] = useState({ width: 0, height: 0 });
  const [sheetHeight, setSheetHeight] = useState(PAGE_HEIGHT_PX);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [canFullscreen, setCanFullscreen] = useState(false);

  const fitWidthZoom = useMemo(() => fitWidthZoomFor(viewportSize.width), [viewportSize.width]);
  const fitPageZoom = useMemo(
    () => fitPageZoomFor(viewportSize.width, viewportSize.height, sheetHeight),
    [viewportSize.width, viewportSize.height, sheetHeight]
  );
  const fitZoom = fitMode === "page" ? fitPageZoom : fitWidthZoom;
  const zoom = manualZoom ?? fitZoom;

  useEffect(() => {
    setCanFullscreen(allowFullscreen && typeof document !== "undefined" && document.fullscreenEnabled === true);
  }, [allowFullscreen]);

  // Taille disponible -> les deux zooms d'ajustement se recalculent depuis
  // cette seule mesure (voir les `useMemo` ci-dessus). `useLayoutEffect` evite
  // un premier rendu a 100% suivi d'un saut visible a l'echelle ajustee.
  useIsomorphicLayoutEffect(() => {
    const node = viewportRef.current;
    if (!node) return;

    setViewportSize(measureContentBox(node));

    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect;
      setViewportSize(rect ? { width: rect.width, height: rect.height } : measureContentBox(node));
    });
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  // Hauteur reelle de la feuille (>= 1 page A4), mesuree AVANT mise a
  // l'echelle : `offsetHeight` ignore les `transform`, la valeur reste donc
  // exploitable pour dimensionner le sizer a n'importe quel zoom.
  useEffect(() => {
    const node = sheetRef.current;
    if (!node) return;

    const measure = () => setSheetHeight(Math.max(PAGE_HEIGHT_PX, node.offsetHeight));
    measure();

    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    observer.observe(node);
    return () => observer.disconnect();
    // `children` volontairement absent : l'observateur suit deja toute
    // variation de hauteur du document. Seuls les etats qui demontent la
    // feuille imposent de re-observer un nouveau noeud.
  }, [isLoading, error]);

  useEffect(() => {
    function handleFullscreenChange() {
      setIsFullscreen(document.fullscreenElement === rootRef.current);
    }
    document.addEventListener("fullscreenchange", handleFullscreenChange);
    return () => document.removeEventListener("fullscreenchange", handleFullscreenChange);
  }, []);

  const changeZoom = useCallback(
    (delta: number) => {
      setManualZoom((current) => {
        const base = current ?? fitZoom;
        return Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, +(base + delta).toFixed(2)));
      });
    },
    [fitZoom]
  );

  const toggleFullscreen = useCallback(async () => {
    const node = rootRef.current;
    if (!node) return;
    try {
      if (document.fullscreenElement === node) {
        await document.exitFullscreen();
      } else {
        await node.requestFullscreen();
      }
    } catch {
      // Refus du navigateur (geste utilisateur perdu, iframe sans
      // autorisation) : l'apercu reste parfaitement utilisable sans.
    }
  }, []);

  const hasDocument = !isLoading && !error;

  return (
    <div
      ref={rootRef}
      className={[styles.stage, isFullscreen ? styles.fullscreen : ""].filter(Boolean).join(" ")}
    >
      <div className={styles.toolbar}>
        {label ? <div className={styles.label}>{label}</div> : <span />}

        <div className={styles.controls}>
          <div className={styles.zoomGroup} role="group" aria-label="Zoom de l'aperçu">
            <button
              type="button"
              className={styles.iconButton}
              onClick={() => changeZoom(-ZOOM_STEP)}
              disabled={!hasDocument || zoom <= ZOOM_MIN}
              aria-label="Réduire l'aperçu"
            >
              −
            </button>
            <span className={styles.zoomValue} aria-live="polite">
              {Math.round(zoom * 100)}%
            </span>
            <button
              type="button"
              className={styles.iconButton}
              onClick={() => changeZoom(ZOOM_STEP)}
              disabled={!hasDocument || zoom >= ZOOM_MAX}
              aria-label="Agrandir l'aperçu"
            >
              +
            </button>
          </div>

          <button
            type="button"
            className={styles.textButton}
            onClick={() => {
              setManualZoom(null);
              setFitMode("width");
            }}
            disabled={!hasDocument || (manualZoom === null && fitMode === "width")}
            aria-pressed={manualZoom === null && fitMode === "width"}
          >
            Ajuster
          </button>

          <button
            type="button"
            className={styles.textButton}
            onClick={() => {
              setManualZoom(null);
              setFitMode("page");
            }}
            disabled={!hasDocument || (manualZoom === null && fitMode === "page")}
            aria-pressed={manualZoom === null && fitMode === "page"}
          >
            Page entière
          </button>

          {canFullscreen ? (
            <button
              type="button"
              className={styles.textButton}
              onClick={toggleFullscreen}
              disabled={!hasDocument}
              aria-pressed={isFullscreen}
            >
              {isFullscreen ? "Quitter le plein écran" : "Plein écran"}
            </button>
          ) : null}

          {actions}
        </div>
      </div>

      <div
        ref={viewportRef}
        className={styles.viewport}
        style={maxHeight !== undefined ? { maxHeight } : undefined}
      >
        {error ? (
          <div className={styles.message}>
            {error}
            {onRetry ? (
              <button type="button" className={styles.retryButton} onClick={onRetry}>
                Réessayer
              </button>
            ) : null}
          </div>
        ) : isLoading ? (
          // Silhouette d'une feuille A4 plutot qu'un spinner nu : la mise en
          // page ne bouge pas quand le document arrive.
          <div
            className={styles.skeletonSheet}
            style={{ width: PAGE_WIDTH_PX * zoom, height: PAGE_HEIGHT_PX * zoom }}
            role="status"
            aria-label="Chargement de l'aperçu"
          />
        ) : (
          <div className={styles.sizer} style={{ width: PAGE_WIDTH_PX * zoom, height: sheetHeight * zoom }}>
            <div className={styles.scaled} style={{ transform: `scale(${zoom})` }}>
              <div ref={sheetRef} className={styles.sheet}>
                <StageErrorBoundary key={documentKey}>{children}</StageErrorBoundary>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
