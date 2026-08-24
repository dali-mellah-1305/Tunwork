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
