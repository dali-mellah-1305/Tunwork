import { renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PAGE_HEIGHT_PX } from "@/utils/pageDimensions";
import { FIT_LEVERS, GROW_LEVERS, MAX_FIT_PASSES, ZOOM_FLOOR, ZOOM_HARD_FLOOR, floorFor } from "./fitLadder";
import {
  FIT_COMPACT_ATTRIBUTE,
  FIT_OVERFLOW_ATTRIBUTE,
  FIT_STATUS_ATTRIBUTE,
  FIT_STATUS_DONE,
  useFitToOnePage,
} from "./useFitToOnePage";

// Contrat couvert ici :
// - la cible UNE PAGE est inconditionnelle (elle ne depend plus de
//   `target_length`, qui pilotait auparavant l'activation du dernier levier -
//   un CV importe depuis un PDF de 2 pages ressortait donc en 2 pages avec le
//   reglage par defaut "auto") ;
// - l'ordre de l'echelle : structure d'abord, MARGES EXTERIEURES en fin de
//   chaine, jamais avant les gaps internes ;
// - les planchers de lisibilite, et leur relachement borne par `fitPass`
//   (passes de rattrapage pilotees par la validation post-rendu du backend).

function readVar(node: HTMLElement, name: string): number {
  return Number(node.style.getPropertyValue(name));
}

/** Noeud dont la hauteur simulee est un multiple fixe d'une page A4. */
function makeNode(heightPages: number): HTMLDivElement {
  const node = document.createElement("div");
  // jsdom ne fait pas de vraie mise en page : `scrollHeight` resterait 0.
  Object.defineProperty(node, "scrollHeight", {
    configurable: true,
    value: PAGE_HEIGHT_PX * heightPages,
  });
  document.body.appendChild(node);
  return node;
}

async function runFit(node: HTMLElement, fitPass = 0): Promise<void> {
  const ref = { current: node };
  renderHook(() => useFitToOnePage(ref, fitPass, [node, fitPass]));
  await waitFor(() => expect(node.getAttribute(FIT_STATUS_ATTRIBUTE)).toBe(FIT_STATUS_DONE));
}

describe("useFitToOnePage — echelle d'optimisation une page", () => {
  it("un contenu qui tient deja ne declenche aucun levier de RETRECISSEMENT, pas meme la mise en colonnes", async () => {
    const node = makeNode(0.5);
    await runFit(node);

    // Aucun levier ne descend sous 1 : le contenu tenait deja au rendu
    // nominal, rien n'a besoin d'etre resserre.
    for (const lever of FIT_LEVERS) expect(readVar(node, lever.variable)).toBeGreaterThanOrEqual(1);
    // Les leviers d'AMPLEUR (memes variables, sens inverse - voir le test
    // dedie plus bas) montent en revanche jusqu'a leur plafond : le mock
    // `scrollHeight` est fige a 0.5 page, donc rien ne fait jamais atteindre
    // GROW_TARGET_RATIO et la boucle epuise chaque levier.
    for (const lever of GROW_LEVERS) expect(readVar(node, lever.variable)).toBeCloseTo(lever.ceiling);
    // Marges exterieures et zoom ne sont jamais un levier d'ampleur.
    expect(readVar(node, "--cv-fit-margin")).toBe(1);
    expect(readVar(node, "--cv-fit-zoom")).toBe(1);
    expect(node.hasAttribute(FIT_COMPACT_ATTRIBUTE)).toBe(false);
    expect(node.hasAttribute(FIT_OVERFLOW_ATTRIBUTE)).toBe(false);
  });

  it("l'ampleur etoffe un CV court jusqu'a bien occuper la page, sans jamais la depasser", async () => {
    // Hauteur simulee qui croit reellement avec l'espacement, comme un vrai
    // document (contrairement au mock fige de makeNode ci-dessus).
    const node = document.createElement("div");
    Object.defineProperty(node, "scrollHeight", {
      configurable: true,
      get: () => {
        const space = Number(node.style.getPropertyValue("--cv-fit-space") || "1");
        return PAGE_HEIGHT_PX * 0.6 * space;
      },
    });
    document.body.appendChild(node);
    await runFit(node);

    expect(readVar(node, "--cv-fit-space")).toBeGreaterThan(1);
    expect(node.scrollHeight).toBeLessThanOrEqual(PAGE_HEIGHT_PX * 0.985);
  });

  it("l'ampleur s'arrete avant de deborder, meme si le plafond d'un levier n'est pas encore atteint", async () => {
    const node = document.createElement("div");
    Object.defineProperty(node, "scrollHeight", {
      configurable: true,
      get: () => {
        const space = Number(node.style.getPropertyValue("--cv-fit-space") || "1");
        // Un tres leger surcroit d'espacement suffit a saturer la page : le
        // plafond du levier (1.18) n'est jamais atteint, c'est la garde
        // anti-depassement qui doit arreter la croissance avant.
        return PAGE_HEIGHT_PX * (0.6 + (space - 1) * 10);
      },
    });
    document.body.appendChild(node);
    await runFit(node);

    expect(node.scrollHeight).toBeLessThanOrEqual(PAGE_HEIGHT_PX * 0.985);
    expect(readVar(node, "--cv-fit-space")).toBeLessThan(GROW_LEVERS[0].ceiling);
  });

  it("un CV qui a du se retrecir n'est jamais regonfle ensuite", async () => {
    // Contenu surdimensionne : le retrecissement s'active. Une fois tombe
    // sous la cible, l'ampleur ne doit PAS reprendre la main et re-etoffer ce
    // qui vient d'etre resserre.
    const node = makeNode(1.4);
    await runFit(node);

    expect(readVar(node, "--cv-fit-space")).toBeLessThanOrEqual(1);
  });

  it("le levier structurel (colonnes) precede toute reduction", async () => {
    // Hauteur qui depasse la cible : la mise en colonnes doit etre posee, car
    // elle ne coute rien visuellement (aucun texte reduit, aucun espace
    // resserre) - c'est le niveau 1 de l'echelle.
    const node = makeNode(1.2);
    await runFit(node);

    expect(node.getAttribute(FIT_COMPACT_ATTRIBUTE)).toBe("1");
  });

  it("les marges exterieures sont le DERNIER levier, apres gaps, interligne et police", async () => {
    // `scrollHeight` decroit avec les gaps internes uniquement : des que
    // --cv-fit-space atteint son plancher, le contenu tient. Les marges
    // exterieures ne doivent alors pas avoir bouge d'un cran.
    const node = document.createElement("div");
    const spaceFloor = floorFor(FIT_LEVERS[0], 0);
    Object.defineProperty(node, "scrollHeight", {
      configurable: true,
      get: () => {
        const space = Number(node.style.getPropertyValue("--cv-fit-space") || "1");
        return space <= spaceFloor + 1e-9 ? PAGE_HEIGHT_PX * 0.9 : PAGE_HEIGHT_PX * 2;
      },
    });
    document.body.appendChild(node);
    await runFit(node);

    expect(readVar(node, "--cv-fit-space")).toBeCloseTo(spaceFloor);
    expect(readVar(node, "--cv-fit-line")).toBe(1);
    expect(readVar(node, "--cv-fit-font")).toBe(1);
    // Le point du correctif : les marges generales sont conservees.
    expect(readVar(node, "--cv-fit-margin")).toBe(1);
    expect(readVar(node, "--cv-fit-zoom")).toBe(1);
  });

  it("un contenu surdimensionne descend jusqu'aux planchers, sans jamais les franchir", async () => {
    const node = makeNode(5);
    await runFit(node);

    for (const lever of FIT_LEVERS) {
      expect(readVar(node, lever.variable)).toBeCloseTo(floorFor(lever, 0));
    }
    // Le zoom "brut" pour ~5 pages serait tres inferieur au plancher : le
    // plancher doit gagner, jamais une valeur type ~0.2 qui rendrait le CV
    // illisible.
    expect(readVar(node, "--cv-fit-zoom")).toBeCloseTo(ZOOM_FLOOR);
    // Et le depassement residuel est SIGNALE, pas masque : c'est ce signal
    // que la boucle de correction du backend consomme.
    expect(node.getAttribute(FIT_OVERFLOW_ATTRIBUTE)).toBe("1");
  });

  it("les passes de rattrapage relachent les planchers, de facon bornee", async () => {
    const node = makeNode(5);
    await runFit(node, MAX_FIT_PASSES);

    for (const lever of FIT_LEVERS) {
      expect(readVar(node, lever.variable)).toBeCloseTo(lever.hardFloor);
      expect(lever.hardFloor).toBeLessThan(lever.floor);
    }
    expect(readVar(node, "--cv-fit-zoom")).toBeCloseTo(ZOOM_HARD_FLOOR);
  });

  it("la cible une page ne depend d'aucun reglage : le zoom s'applique meme sans demande explicite", async () => {
    // Regression : le dernier levier etait conditionne a
    // `target_length === "one_page"`, valeur NON par defaut. Un CV importe
    // depuis un document de 2 pages ressortait donc en 2 pages dans le cas
    // courant. Le hook ne recoit plus ce reglage du tout.
    const node = makeNode(1.4);
    await runFit(node);

    expect(readVar(node, "--cv-fit-zoom")).toBeLessThan(1);
    expect(readVar(node, "--cv-fit-zoom")).toBeGreaterThanOrEqual(ZOOM_FLOOR);
  });
});
