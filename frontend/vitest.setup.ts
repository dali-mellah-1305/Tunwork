import { vi } from "vitest";
import "@testing-library/jest-dom/vitest";

// jsdom n'implemente pas ResizeObserver. Utilise par PreviewPane pour
// estimer le nombre de pages A4 - sans stub, tout rendu qui monte
// PreviewPane (ex. CvEditorShell) leve une ReferenceError non rattrapee.
if (typeof globalThis.ResizeObserver === "undefined") {
  globalThis.ResizeObserver = class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}

// `next/font/google` (voir styles/fonts.ts) n'existe reellement qu'a travers
// le compilateur Next.js (webpack/SWC reecrit l'import a la volee) : sous
// Vitest, le module reel importe est un stub vide et appeler `Inter(...)`
// leve une TypeError. Mock global plutot qu'un mock par fichier de test,
// puisque `CvDocument` - et donc ce module - est monte transitivement par de
// nombreux composants (CvEditorShell, TemplateStep, TemplatePreviewModal...)
// sans rapport avec le chargement des polices. Une entree par police
// utilisee dans styles/fonts.ts : a completer si une police y est ajoutee.
vi.mock("next/font/google", () => {
  const makeFontLoader = (name: string) => (options: { variable?: string } = {}) => ({
    className: `mock-font-${name}`,
    variable: options.variable ?? `--mock-font-${name}`,
    style: { fontFamily: `mock-font-${name}` },
  });
  return {
    Manrope: makeFontLoader("manrope"),
    Newsreader: makeFontLoader("newsreader"),
    Inter: makeFontLoader("inter"),
    Source_Sans_3: makeFontLoader("source-sans-3"),
    Lato: makeFontLoader("lato"),
    Roboto: makeFontLoader("roboto"),
    Outfit: makeFontLoader("outfit"),
    Poppins: makeFontLoader("poppins"),
    IBM_Plex_Sans: makeFontLoader("ibm-plex-sans"),
    Merriweather: makeFontLoader("merriweather"),
    Playfair_Display: makeFontLoader("playfair-display"),
    EB_Garamond: makeFontLoader("eb-garamond"),
  };
});
