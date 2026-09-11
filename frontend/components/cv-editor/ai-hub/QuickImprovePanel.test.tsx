import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { ToastProvider } from "@/context/ToastContext";
import { cvImproveService } from "@/services/cvImprove";
import { ApiError } from "@/types";
import { DEFAULT_DESIGN_SETTINGS, type Cv } from "@/types/cv";
import { QuickImprovePanel } from "./QuickImprovePanel";

// Quota IA (3_Essaies.md) : le nombre restant vient exclusivement du champ
// `quota` renvoye par le backend - jamais d'un compteur local.

const applyProposals = vi.fn();
let currentCv: Cv;

vi.mock("@/hooks/useCvEditor", () => ({
  useCvEditor: () => ({ cv: currentCv, applyProposals }),
}));

vi.mock("@/services/cvImprove", () => ({
  cvImproveService: {
    contentCatalog: vi.fn().mockResolvedValue({ groups: [], parameters: [], free_note_max_length: 200 }),
    formCatalog: vi.fn().mockResolvedValue({ groups: [], parameters: [], free_note_max_length: 200 }),
    improveContent: vi.fn(),
    improveForm: vi.fn(),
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
  } as Cv;
}

function renderPanel() {
  return render(
    <ToastProvider>
      <QuickImprovePanel onClose={vi.fn()} onAdvanced={vi.fn()} />
    </ToastProvider>
  );
}

beforeEach(() => {
  currentCv = makeCv();
  vi.mocked(cvImproveService.improveContent).mockReset();
  vi.mocked(cvImproveService.improveForm).mockReset();
});

describe("QuickImprovePanel - quota IA (3_Essaies.md)", () => {
  it("affiche le nombre de generations restantes renvoye par le backend (remaining=2)", async () => {
    vi.mocked(cvImproveService.improveContent).mockResolvedValue({
      proposals: [],
      missing_info: [],
      deterministic_count: 0,
      ai_available: true,
      quota: { limit: 3, remaining: 2, next_available_at: null },
    });
    vi.mocked(cvImproveService.improveForm).mockResolvedValue({
      proposals: [],
      missing_info: [],
      deterministic_count: 0,
      ai_available: true,
      quota: { limit: 3, remaining: 2, next_available_at: null },
    });

    renderPanel();

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(
        "Il vous reste 2 générations disponibles dans les prochaines 24 heures."
      );
    });
  });

  it("annonce le dernier essai different au singulier (remaining=0)", async () => {
    vi.mocked(cvImproveService.improveContent).mockResolvedValue({
      proposals: [],
      missing_info: [],
      deterministic_count: 0,
      ai_available: true,
      quota: { limit: 3, remaining: 0, next_available_at: "2026-09-11T08:00:00Z" },
    });
    vi.mocked(cvImproveService.improveForm).mockResolvedValue({
      proposals: [],
      missing_info: [],
      deterministic_count: 0,
      ai_available: true,
      quota: { limit: 3, remaining: 0, next_available_at: "2026-09-11T08:00:00Z" },
    });

    renderPanel();

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent("Vous avez utilisé vos 3 générations disponibles.");
    });
  });

  it("envoie le meme X-Generation-Id aux deux appels (Contenu + Forme = un seul essai)", async () => {
    vi.mocked(cvImproveService.improveContent).mockResolvedValue({
      proposals: [],
      missing_info: [],
      deterministic_count: 0,
      ai_available: true,
      quota: { limit: 3, remaining: 1, next_available_at: null },
    });
    vi.mocked(cvImproveService.improveForm).mockResolvedValue({
      proposals: [],
      missing_info: [],
      deterministic_count: 0,
      ai_available: true,
      quota: { limit: 3, remaining: 1, next_available_at: null },
    });

    renderPanel();

    await waitFor(() => {
      expect(cvImproveService.improveContent).toHaveBeenCalled();
      expect(cvImproveService.improveForm).toHaveBeenCalled();
    });

    const contentGenerationId = vi.mocked(cvImproveService.improveContent).mock.calls[0][2];
    const formGenerationId = vi.mocked(cvImproveService.improveForm).mock.calls[0][2];
    expect(contentGenerationId).toBeTruthy();
    expect(contentGenerationId).toBe(formGenerationId);
  });

  it("affiche le message backend et desactive le bouton Reessayer sur un 429", async () => {
    vi.mocked(cvImproveService.improveContent).mockRejectedValue(
      new ApiError(429, {
        message: "Limite de génération atteinte. Votre prochaine génération sera disponible à partir de 14:05.",
      })
    );
    vi.mocked(cvImproveService.improveForm).mockResolvedValue({
      proposals: [],
      missing_info: [],
      deterministic_count: 0,
      ai_available: true,
    });

    renderPanel();

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        "Limite de génération atteinte. Votre prochaine génération sera disponible à partir de 14:05."
      );
    });

    // Le message backend fait deja foi : aucune logique de date recalculee cote client.
    expect(screen.queryByText("Réessayer")).not.toBeInTheDocument();
  });
});
