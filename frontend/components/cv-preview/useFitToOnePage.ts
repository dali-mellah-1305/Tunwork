import { useEffect, type RefObject } from "react";
import { PAGE_HEIGHT_PX } from "@/utils/pageDimensions";
import { FIT_LEVERS, GROW_LEVERS, GROW_TARGET_RATIO, ZOOM_VARIABLE, floorFor, zoomFloorFor } from "./fitLadder";

// Marge de securite sous la vraie hauteur A4 : le moteur d'impression de
// Chromium peut arrondir les metriques de police differemment de la mesure
// ecran (scrollHeight) qui pilote cet ajustement, un CV cale pile a 297mm
// pourrait donc deborder de quelques dixiemes de mm et declencher une page 2
// quasi vide. Viser ~4mm de marge absorbe cet ecart sans impact visuel.
const TARGET_HEIGHT_PX = PAGE_HEIGHT_PX * 0.985;

// Marge appliquee sur le facteur zoom lui-meme, pour la meme raison que
// TARGET_HEIGHT_PX (le zoom CSS re-suit un calcul lineaire a partir d'une
// mesure a zoom=1, un residu d'arrondi est possible).
const ZOOM_SAFETY = 0.99;

export const FIT_STATUS_ATTRIBUTE = "data-cv-fit-status";
export const FIT_STATUS_DONE = "done";
/** Pose a "1" quand la mise en colonnes compacte (levier structurel) est active. */
export const FIT_COMPACT_ATTRIBUTE = "data-cv-fit-compact";
/**
 * Pose a "1" quand le contenu depasse ENCORE une page alors que tous les
 * leviers sont a leur plancher. Aucun contenu n'est masque pour autant (le
 * CV deborde alors visiblement) : c'est le signal que la boucle de correction
 * cote backend doit relancer une passe plus agressive, et qu'au-dela il faut
 * alleger le contenu plutot que le rendu.
 */
export const FIT_OVERFLOW_ATTRIBUTE = "data-cv-fit-overflow";

function setVar(el: HTMLElement, name: string, value: number): void {
  el.style.setProperty(name, String(value));
}

/**
 * Attend que chaque image DEJA presente dans `target` ait fini de decoder
 * (ou ait definitivement echoue) avant de mesurer : une photo qui finit de
 * charger APRES le calcul change la hauteur reelle du document sans que rien
 * ne revienne recalculer l'ajustement (voir plan_modelcv.md, decouverte #4).
 * `img.decode()` se resout/rejette des que la ressource est disponible ou
 * definitivement en erreur - jamais indefiniment sur une image qui charge
 * encore, ce qui est le comportement voulu ici (attendre tant qu'il y a une
 * chance que la hauteur change).
 */
async function waitForImages(target: HTMLElement): Promise<void> {
  const images = Array.from(target.querySelectorAll("img"));
  await Promise.allSettled(
    images.map((img) => (typeof img.decode === "function" ? img.decode() : Promise.resolve()))
  );
}

/**
 * Fait tenir le CV rendu par `ref` sur UNE page A4, sans jamais couper ni
 * masquer de contenu.
 *
 * Garantie INCONDITIONNELLE (regle produit : quel que soit le format
 * importe - PDF, DOCX, JPG, JPEG, PNG - et quel que soit le nombre de pages
 * du fichier d'origine, le CV genere vise une seule page A4). Auparavant
 * cette garantie etait conditionnee au reglage `target_length === "one_page"`
 * : un CV importe depuis un PDF de 2 pages ressortait donc en 2 pages des
 * que le reglage etait "auto" (sa valeur par defaut), c'est-a-dire dans le
 * cas courant. `target_length` ne pilote plus la pagination.
 *
 * Ordre des leviers : voir `fitLadder.ts`. Le point important est que les
 * MARGES EXTERIEURES (--cv-fit-margin) et la typographie viennent en fin de
 * chaine, apres la mise en colonnes et le resserrement des espaces internes.
 *
 * `zoom` (pas `transform: scale`) est utilise pour le dernier recours : un
 * `transform` ne change que le rendu visuel, pas la hauteur de mise en page
 * que Chromium utilise pour decider des sauts de page a l'impression - un CV
 * "scale" via `transform` continuerait donc a deborder sur une deuxieme page
 * PDF (invisible a l'ecran mais bien presente dans le fichier).
 *
 * `fitPass` (0 par defaut) relache progressivement les planchers : il est
 * pilote par la boucle de correction du backend (`?fitPass=N` sur la page
 * d'impression), qui compte les pages du PDF REELLEMENT produit et relance
 * un rendu tant qu'il en reste plus d'une (voir cv_export_service.py).
 *
 * Le noeud `ref` recoit `data-cv-fit-status="done"` une fois l'ajustement
 * termine : c'est le signal que le backend attend avant de capturer le
 * PDF/PNG/JPEG final, plutot que de figer un etat intermediaire encore en
 * cours d'ajustement. Ce signal n'est jamais pose par un passage devenu
 * obsolete (voir le test `cancelled`, qui couvre aussi la fin de
 * `waitForImages`).
 *
 * Symetrique du retrecissement : si le rendu NOMINAL tenait deja largement
 * (CV court), une echelle d'AMPLEUR (voir GROW_LEVERS, fitLadder.ts) etoffe
 * progressivement espaces internes / interligne / typographie secondaire
 * jusqu'a occuper GROW_TARGET_RATIO de la page - jamais au-dela d'une page,
 * et jamais si un retrecissement a ete necessaire (voir `fitsAtNominal`).
 */
export function useFitToOnePage(
  ref: RefObject<HTMLElement | null>,
  fitPass: number,
  deps: readonly unknown[]
): void {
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

      await waitForImages(el);
      if (cancelled) return;

      const target = el;
      for (const lever of FIT_LEVERS) setVar(target, lever.variable, 1);
      setVar(target, ZOOM_VARIABLE, 1);
      target.removeAttribute(FIT_STATUS_ATTRIBUTE);
      target.removeAttribute(FIT_COMPACT_ATTRIBUTE);
      target.removeAttribute(FIT_OVERFLOW_ATTRIBUTE);

      const measure = () => target.scrollHeight;
      const fits = () => measure() <= TARGET_HEIGHT_PX;
      // Capture AVANT tout retrecissement : pilote la branche d'ampleur en
      // fin de fonction. Un CV qui debordait au rendu nominal et que le
      // retrecissement a fait rentrer ne doit jamais etre "regonfle" ensuite
      // - seul un CV qui tenait deja largement doit l'etre.
      const fitsAtNominal = fits();

      // --- Niveau 1 : structure ------------------------------------------
      // Mise en colonnes des sections a entrees courtes : exploite la
      // largeur inutilisee AVANT de toucher au moindre espacement ou a la
      // moindre taille de texte. Gratuit visuellement, donc systematique des
      // que le contenu depasse - et seulement dans ce cas (un CV court garde
      // sa mise en page aeree d'origine).
      if (!fits()) {
        target.setAttribute(FIT_COMPACT_ATTRIBUTE, "1");
      }

      // --- Niveaux 2 a 5 : espaces internes, interligne, typographie,
      //     puis seulement marges exterieures --------------------------------
      for (const lever of FIT_LEVERS) {
        if (fits()) break;
        const floor = floorFor(lever, fitPass);
        let value = 1;
        while (value > floor && !fits()) {
          value = Math.max(floor, +(value - lever.step).toFixed(4));
          setVar(target, lever.variable, value);
        }
      }

      // --- Dernier recours : zoom global ---------------------------------
      // Borne par un plancher de lisibilite : au-dela, on prefere signaler
      // le depassement (data-cv-fit-overflow) plutot que produire un CV
      // techniquement d'une page mais illisible. Aucun contenu n'est masque
      // ni tronque dans ce cas.
      const heightBeforeZoom = measure();
      if (heightBeforeZoom > TARGET_HEIGHT_PX) {
        const floor = zoomFloorFor(fitPass);
        const rawZoom = (TARGET_HEIGHT_PX / heightBeforeZoom) * ZOOM_SAFETY;
        setVar(target, ZOOM_VARIABLE, Math.max(floor, rawZoom));
        if (rawZoom < floor) {
          target.setAttribute(FIT_OVERFLOW_ATTRIBUTE, "1");
        }
      }

      // --- Ampleur : mieux occuper la page quand il en reste beaucoup ----
      // Symetrique du bloc ci-dessus, mais seulement si RIEN au-dessus n'a du
      // se resserrer (voir fitsAtNominal). Meme ordre de leviers, du moins au
      // plus coûteux, et meme garde-fou : jamais au-dela d'une page, quitte a
      // s'arreter avant le plafond d'un levier.
      if (fitsAtNominal) {
        const growTarget = TARGET_HEIGHT_PX * GROW_TARGET_RATIO;
        for (const lever of GROW_LEVERS) {
          if (measure() >= growTarget) break;
          let value = 1;
          while (value < lever.ceiling && measure() < growTarget) {
            const next = Math.min(lever.ceiling, +(value + lever.step).toFixed(4));
            setVar(target, lever.variable, next);
            if (measure() > TARGET_HEIGHT_PX) {
              // Ce cran suffirait a deborder : on revient au dernier cran
              // sur, et on n'essaie plus ce levier.
              setVar(target, lever.variable, value);
              break;
            }
            value = next;
          }
        }
      }

      if (cancelled) return;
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
