import { useEffect, type RefObject } from "react";
import { PAGE_HEIGHT_PX } from "@/utils/pageDimensions";

// Marge de securite sous la vraie hauteur A4 : le moteur d'impression de
// Chromium peut arrondir les metriques de police differemment de la mesure
// ecran (scrollHeight) qui pilote cet ajustement, un CV cale pile a 297mm
// pourrait donc deborder de quelques dixiemes de mm et declencher une page 2
// quasi vide. Viser ~4mm de marge absorbe cet ecart sans impact visuel.
const TARGET_HEIGHT_PX = PAGE_HEIGHT_PX * 0.985;

// Les leviers sont appliques dans cet ordre (le moins couteux visuellement
// d'abord) : on epuise chaque palier avant de passer au suivant.
const SPACE_MIN = 0.55;
const SPACE_STEP = 0.05;
const FONT_MIN = 0.9;
const FONT_STEP = 0.02;

// Marge appliquee sur le facteur zoom lui-meme, pour la meme raison que
// TARGET_HEIGHT_PX (le zoom CSS re-suit un calcul lineaire a partir d'une
// mesure a zoom=1, un residu d'arrondi est possible).
const ZOOM_SAFETY = 0.99;

export const FIT_STATUS_ATTRIBUTE = "data-cv-fit-status";
export const FIT_STATUS_DONE = "done";

function setVar(el: HTMLElement, name: string, value: number): void {
  el.style.setProperty(name, String(value));
}

/**
 * Fait tenir le CV rendu par `ref` sur une seule page A4, sans jamais couper
 * de contenu : reduit d'abord les espacements (page/section/gaps/interlignes
 * via --cv-fit-space), puis les tailles de police et la photo (--cv-fit-font),
 * et seulement en dernier recours applique un `zoom` CSS global
 * (--cv-fit-zoom) qui garantit mathematiquement le tenue en une page quel que
 * soit le volume de contenu.
 *
 * `zoom` (pas `transform: scale`) est utilise pour ce dernier recours : un
 * `transform` ne change que le rendu visuel, pas la hauteur de mise en page
 * que Chromium utilise pour decider des sauts de page a l'impression - un CV
 * "scale" via `transform` continuerait donc a deborder sur une deuxieme page
 * PDF (invisible a l'ecran mais bien presente dans le fichier).
 *
 * Le noeud `ref` recoit `data-cv-fit-status="done"` une fois l'ajustement
 * termine : c'est le signal que le backend (Playwright, voir
 * cv_export_service.py) attend avant de capturer le PDF/PNG/JPEG final,
 * plutot que de figer un etat intermediaire encore en cours d'ajustement.
 */
export function useFitToOnePage(ref: RefObject<HTMLElement | null>, deps: readonly unknown[]): void {
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => {
    let cancelled = false;

    async function run() {
      const el = ref.current;
      if (!el) return;

      // Les polices custom (--font-sans/--font-serif) chargent de facon
      // asynchrone : mesurer avant leur application donnerait une hauteur
      // sous-estimee avec la police de secours, invalidant l'ajustement des
      // que la vraie police s'applique.
      const fonts = (document as Document & { fonts?: { ready?: Promise<unknown> } }).fonts;
      if (fonts?.ready) {
        try {
          await fonts.ready;
        } catch {
          // Ignore : navigateur sans support complet de la Font Loading API.
        }
      }
      if (cancelled) return;

      const target = el;
      setVar(target, "--cv-fit-space", 1);
      setVar(target, "--cv-fit-font", 1);
      setVar(target, "--cv-fit-zoom", 1);
      target.removeAttribute(FIT_STATUS_ATTRIBUTE);

      const measure = () => target.scrollHeight;

      let space = 1;
      while (space > SPACE_MIN && measure() > TARGET_HEIGHT_PX) {
        space = Math.max(SPACE_MIN, +(space - SPACE_STEP).toFixed(2));
        setVar(target, "--cv-fit-space", space);
      }

      let font = 1;
      while (font > FONT_MIN && measure() > TARGET_HEIGHT_PX) {
        font = Math.max(FONT_MIN, +(font - FONT_STEP).toFixed(2));
        setVar(target, "--cv-fit-font", font);
      }

      const finalHeight = measure();
      if (finalHeight > TARGET_HEIGHT_PX) {
        const zoom = (TARGET_HEIGHT_PX / finalHeight) * ZOOM_SAFETY;
        setVar(target, "--cv-fit-zoom", zoom);
      }

      target.setAttribute(FIT_STATUS_ATTRIBUTE, FIT_STATUS_DONE);
    }

    run();
    return () => {
      cancelled = true;
    };
    // deps est fourni par l'appelant (contenu + design du CV) : on ne veut
    // reagir qu'a ces changements-la, pas a l'identite de `ref`.
  }, deps);
}
