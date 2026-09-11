import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { ToastProvider } from "@/context/ToastContext";
import { cvService } from "@/services/cv";
import { cvTemplatesService } from "@/services/cvTemplates";
import { DEFAULT_DESIGN_SETTINGS, type Cv } from "@/types/cv";
import { CvReviewPanel } from "./CvReviewPanel";

// M02 (plan_modelcv.md) : le telechargement est reconstruit cote serveur a
// partir du CV persiste - lance sans flush prealable, il peut recuperer une
// version anterieure aux toutes dernieres saisies (fenetre de debounce).

const flushPending = vi.fn();

vi.mock("@/hooks/useCvEditor", () => ({
  useCvEditor: () => ({ cv: currentCv, flushPending }),
}));

vi.mock("@/services/cv", () => ({
  cvService: {
    exportCv: vi.fn(),
  },
}));

vi.mock("@/services/cvTemplates", () => ({
  cvTemplatesService: {
    list: vi.fn().mockResolvedValue([]),
  },
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

// Hors sujet pour ces tests (flush avant export) : eviter de monter tout le
// pipeline de rendu/pagination du CV (polices, ResizeObserver, useFitToOnePage).
vi.mock("@/components/cv-preview/CvDocument", () => ({
  CvDocument: () => <div data-testid="cv-document-stub" />,
}));
vi.mock("@/components/cv-preview/CvPreviewStage", () => ({
  CvPreviewStage: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

let currentCv: Cv;

function makeCv(overrides: Partial<Cv> = {}): Cv {
  return {
    id: 42,
    name: "Mon CV",
    status: "draft",
    language: "fr",
    first_name: "Ada",
    last_name: "Lovelace",
    email: "ada@example.com",
    other_links: [],
    visible_optional_fields: [],
    design_settings: DEFAULT_DESIGN_SETTINGS,
    template_id: "europass_classic",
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

function renderPanel() {
  return render(
    <ToastProvider>
      <CvReviewPanel onEdit={vi.fn()} />
    </ToastProvider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  currentCv = makeCv();
  vi.mocked(cvTemplatesService.list).mockResolvedValue([]);
  // jsdom n'implemente pas ces deux API : le lien de telechargement genere
  // par `handleDownload` en a besoin pour ne pas planter le rendu du test.
  global.URL.createObjectURL = vi.fn(() => "blob:mock");
  global.URL.revokeObjectURL = vi.fn();
  // jsdom tente une vraie navigation sur `link.click()` (href = blob mock) :
  // hors sujet ici, seul l'appel a `exportCv` nous interesse.
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
});

describe("CvReviewPanel - telechargement face a l'autosave en attente", () => {
  it("attend le flush avant d'exporter, et exporte si la sauvegarde reussit", async () => {
    flushPending.mockResolvedValue(true);
    vi.mocked(cvService.exportCv).mockResolvedValue({
      blob: new Blob(["pdf"]),
      filename: "cv.pdf",
    });

    renderPanel();
    fireEvent.click(await screen.findByRole("button", { name: "Télécharger" }));

    await waitFor(() => expect(cvService.exportCv).toHaveBeenCalledTimes(1));
    expect(flushPending).toHaveBeenCalledTimes(1);
  });

  it("n'exporte pas si le flush echoue, et le signale par un toast", async () => {
    flushPending.mockResolvedValue(false);

    renderPanel();
    fireEvent.click(await screen.findByRole("button", { name: "Télécharger" }));

    await screen.findByText(/sauvegarde.*a échoué/);
    expect(cvService.exportCv).not.toHaveBeenCalled();
  });
});
