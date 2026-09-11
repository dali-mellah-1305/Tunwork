import { act, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { CvEditorProvider } from "@/context/CvEditorContext";
import { useCvEditor } from "@/hooks/useCvEditor";
import { cvService } from "@/services/cv";
import { cvVersionService } from "@/services/cvVersions";
import { cvImproveService } from "@/services/cvImprove";
import { DEFAULT_DESIGN_SETTINGS, DEFAULT_TEMPLATE_ID, type Cv } from "@/types/cv";

// M01/M02 (plan_modelcv.md) : `applyStyle` doit attendre et verifier le
// flush de l'autosave en cours avant d'ecrire un nouveau style, sinon une
// ecriture "core" (design_settings/sections_order inclus, cf.
// `pickCoreUpdatePayload`) partie avant peut atterrir APRES le PATCH de
// style et effacer le preset qu'on vient d'appliquer.

vi.mock("@/services/cv", () => ({
  cvService: {
    get: vi.fn(),
    update: vi.fn(),
    replaceExperiences: vi.fn().mockResolvedValue([]),
    replaceEducation: vi.fn().mockResolvedValue([]),
    replaceSkills: vi.fn().mockResolvedValue([]),
    replaceLanguages: vi.fn().mockResolvedValue([]),
    replaceCertifications: vi.fn().mockResolvedValue([]),
    replaceProjects: vi.fn().mockResolvedValue([]),
    replaceCustomSections: vi.fn().mockResolvedValue([]),
  },
}));

vi.mock("@/services/cvVersions", () => ({
  cvVersionService: {
    history: vi.fn(),
    undo: vi.fn(),
    redo: vi.fn(),
    applyProposals: vi.fn(),
  },
}));

vi.mock("@/services/cvImprove", () => ({
  cvImproveService: {
    updateStyle: vi.fn(),
    previewStyle: vi.fn(),
  },
}));

function makeCv(overrides: Partial<Cv> = {}): Cv {
  return {
    id: 42,
    name: "Mon CV",
    status: "draft",
    language: "fr",
    other_links: [],
    visible_optional_fields: [],
    design_settings: DEFAULT_DESIGN_SETTINGS,
    template_id: DEFAULT_TEMPLATE_ID,
    sections_order: [],
    hidden_sections: [],
    experiences: [],
    education_entries: [],
    skills: [],
    languages: [],
    certifications: [],
    projects: [],
    custom_sections: [],
    completeness_score: 0,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    ...overrides,
  };
}

// Sonde minimale : expose juste ce qu'il faut piloter/observer depuis les
// tests, sans monter le wizard complet (hors sujet ici, cf. CvEditorShell.test.tsx
// pour les tests de navigation).
function Probe() {
  const { cv, updateCore, applyStyle } = useCvEditor();
  return (
    <div>
      <span data-testid="headline">{cv?.headline ?? ""}</span>
      <span data-testid="template">{cv?.template_id ?? ""}</span>
      <button onClick={() => updateCore({ headline: "Titre modifié" })}>update-core</button>
      <button
        onClick={() => {
          applyStyle({ template_id: "executive_modern", label: "Modèle : Exécutif Moderne" }).catch(() => {
            // Les tests d'echec verifient l'absence d'ecriture, pas cette exception.
          });
        }}
      >
        apply-style
      </button>
    </div>
  );
}

function renderProbe(cv: Cv) {
  vi.mocked(cvService.get).mockResolvedValue(cv);
  return render(
    <CvEditorProvider cvId={cv.id}>
      <Probe />
    </CvEditorProvider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(cvVersionService.history).mockResolvedValue({
    versions: [],
    current_version_id: null,
    can_undo: false,
    can_redo: false,
  });
});

describe("CvEditorContext - applyStyle face a l'autosave en attente", () => {
  it("attend le flush de l'autosave AVANT d'ecrire le style, dans cet ordre", async () => {
    const cv = makeCv();
    const callOrder: string[] = [];
    vi.mocked(cvService.update).mockImplementation(async () => {
      callOrder.push("core-update");
      return makeCv({ headline: "Titre modifié" });
    });
    vi.mocked(cvImproveService.updateStyle).mockImplementation(async () => {
      callOrder.push("apply-style");
      return makeCv({ headline: "Titre modifié", template_id: "executive_modern" });
    });

    renderProbe(cv);
    await screen.findByTestId("headline");

    act(() => screen.getByText("update-core").click());
    // Saisie en attente (debounce 900ms) : applyStyle doit la vider avant
    // d'ecrire, pas la laisser retomber apres.
    await act(async () => {
      screen.getByText("apply-style").click();
      await Promise.resolve();
    });

    await waitFor(() => expect(cvImproveService.updateStyle).toHaveBeenCalledTimes(1));
    expect(cvService.update).toHaveBeenCalledTimes(1);
    expect(callOrder).toEqual(["core-update", "apply-style"]);
  });

  it("n'ecrit pas le style si le flush de l'autosave echoue, et le signale par une exception", async () => {
    const cv = makeCv();
    vi.mocked(cvService.update).mockRejectedValue(new Error("reseau indisponible"));

    renderProbe(cv);
    await screen.findByTestId("headline");

    act(() => screen.getByText("update-core").click());
    await act(async () => {
      screen.getByText("apply-style").click();
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(cvImproveService.updateStyle).not.toHaveBeenCalled();
    // Le modele affiche reste celui d'avant : rien n'a ete applique a moitie.
    expect(screen.getByTestId("template").textContent).toBe(DEFAULT_TEMPLATE_ID);
  });

  it("ignore un second appel concurrent pendant qu'une application de style est en cours", async () => {
    const cv = makeCv();
    let resolveUpdateStyle: (value: Cv) => void = () => {};
    vi.mocked(cvImproveService.updateStyle).mockImplementation(
      () =>
        new Promise<Cv>((resolve) => {
          resolveUpdateStyle = resolve;
        })
    );

    renderProbe(cv);
    await screen.findByTestId("headline");

    act(() => screen.getByText("apply-style").click());
    // Attend que le PATCH soit reellement parti (flush resolu, requete en
    // vol) avant de simuler le second clic - c'est ce "en cours" que le
    // verrou doit couvrir, pas seulement la fenetre synchrone du premier clic.
    await waitFor(() => expect(cvImproveService.updateStyle).toHaveBeenCalledTimes(1));

    act(() => screen.getByText("apply-style").click());
    // Le second clic, pendant que le premier PATCH est encore en vol, ne doit
    // jamais declencher une deuxieme version pour un seul choix.
    expect(cvImproveService.updateStyle).toHaveBeenCalledTimes(1);

    await act(async () => {
      resolveUpdateStyle(makeCv({ template_id: "executive_modern" }));
      await Promise.resolve();
    });
    await waitFor(() => expect(screen.getByTestId("template").textContent).toBe("executive_modern"));
  });
});
