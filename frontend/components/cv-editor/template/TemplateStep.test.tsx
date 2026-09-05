import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { ToastProvider } from "@/context/ToastContext";
import { cvTemplatesService } from "@/services/cvTemplates";
import { DEFAULT_DESIGN_SETTINGS, type Cv } from "@/types/cv";
import type { CvTemplate, TemplateRecommendation } from "@/types/cvTemplate";
import { TemplateStep } from "./TemplateStep";

const applyStyle = vi.fn().mockResolvedValue(undefined);

vi.mock("@/hooks/useCvEditor", () => ({
  useCvEditor: () => ({ cv: currentCv, applyStyle }),
}));

vi.mock("@/services/cvTemplates", () => ({
  cvTemplatesService: {
    list: vi.fn(),
    recommendation: vi.fn(),
  },
}));

let currentCv: Cv;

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
  };
}

function makeTemplate(overrides: Partial<CvTemplate> & Pick<CvTemplate, "id" | "name" | "family">): CvTemplate {
  return {
    slug: overrides.id,
    family_label:
      overrides.family === "executive" ? "Exécutif" : overrides.family === "ats_canadian" ? "Canadien ATS" : "Europass",
    description: "Description du modèle.",
    target_markets: ["FR"],
    ats_level: "ok",
    photo_allowed: true,
    layout_type: "single",
    columns: 1,
    page_format: "A4",
    supported_languages: ["fr", "en"],
    preview_variant: overrides.id,
    preview_primary_color: "#1E3A5F",
    preview_accent_color: "#2563EB",
    renderer: overrides.family === "executive" ? "executive" : overrides.family === "ats_canadian" ? "ats" : "europass",
    active: true,
    display_order: 0,
    ...overrides,
  };
}

const TEMPLATES: CvTemplate[] = [
  makeTemplate({ id: "executive_classic", name: "Exécutif Classique", family: "executive", display_order: 1 }),
  makeTemplate({ id: "executive_modern", name: "Exécutif Moderne", family: "executive", display_order: 2 }),
  makeTemplate({ id: "executive_premium", name: "Exécutif Premium", family: "executive", display_order: 3 }),
  makeTemplate({
    id: "ats_canadian_classic",
    name: "Canadien Classique ATS",
    family: "ats_canadian",
    ats_level: "safe",
    photo_allowed: false,
    target_markets: ["CA", "US"],
    display_order: 4,
  }),
  makeTemplate({
    id: "ats_canadian_modern",
    name: "Canadien Moderne ATS",
    family: "ats_canadian",
    ats_level: "safe",
    photo_allowed: false,
    target_markets: ["CA", "US"],
    display_order: 5,
  }),
  makeTemplate({
    id: "ats_canadian_minimal",
    name: "Canadien Minimal ATS",
    family: "ats_canadian",
    ats_level: "safe",
    photo_allowed: false,
    target_markets: ["CA", "US", "UK"],
    display_order: 6,
  }),
  makeTemplate({ id: "europass_classic", name: "Europass Classique", family: "europass", display_order: 7 }),
  makeTemplate({ id: "europass_modern", name: "Europass Moderne", family: "europass", display_order: 8 }),
  makeTemplate({ id: "europass_compact", name: "Europass Compact", family: "europass", display_order: 9 }),
];

function renderStep(overrides: Partial<Cv> = {}, recommendation: TemplateRecommendation | null = null) {
  currentCv = makeCv(overrides);
  vi.mocked(cvTemplatesService.list).mockResolvedValue(TEMPLATES);
  vi.mocked(cvTemplatesService.recommendation).mockResolvedValue(recommendation);
  return render(
    <ToastProvider>
      <TemplateStep />
    </ToastProvider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe("TemplateStep — bibliothèque", () => {
  it("affiche les 9 modèles du catalogue", async () => {
    renderStep();

    for (const template of TEMPLATES) {
      expect(await screen.findByText(template.name)).toBeInTheDocument();
    }
  });

  it("marque le modèle actuellement choisi comme sélectionné", async () => {
    renderStep({ template_id: "ats_canadian_classic" });
    await screen.findByText("Canadien Classique ATS");

    const card = screen.getByTestId("template-card-ats_canadian_classic");
    expect(within(card).getByText("✓ Modèle sélectionné")).toBeInTheDocument();
  });

  it("un clic sur Sélectionner applique le bon template_id", async () => {
    renderStep({ template_id: "europass_classic" });
    await screen.findByText("Exécutif Moderne");

    const card = screen.getByTestId("template-card-executive_modern");
    fireEvent.click(within(card).getByRole("button", { name: "Sélectionner" }));

    await waitFor(() =>
      expect(applyStyle).toHaveBeenCalledWith(expect.objectContaining({ template_id: "executive_modern" }))
    );
  });

  it("affiche le bandeau 'Recommandé pour ce candidat' sur la carte renvoyée par l'API", async () => {
    renderStep({ template_id: "europass_classic" }, {
      template: TEMPLATES.find((t) => t.id === "ats_canadian_classic")!,
      reason: "Vous ciblez le Canada.",
    });

    await screen.findByText("Canadien Classique ATS");
    expect(screen.getByText("Recommandé pour ce candidat")).toBeInTheDocument();
  });

  it("le filtre de famille réduit la liste affichée", async () => {
    renderStep();
    await screen.findByText("Exécutif Classique");

    fireEvent.click(screen.getByRole("button", { name: "Canadien ATS" }));

    expect(screen.queryByText("Exécutif Classique")).not.toBeInTheDocument();
    expect(screen.getByText("Canadien Classique ATS")).toBeInTheDocument();
    expect(screen.getByText("Canadien Moderne ATS")).toBeInTheDocument();
    expect(screen.getByText("Canadien Minimal ATS")).toBeInTheDocument();
  });
});

describe("TemplateStep — comparaison", () => {
  it("l'onglet Comparer les modèles affiche l'étude comparative des 3 familles", async () => {
    renderStep();
    await screen.findByText("Exécutif Classique");

    fireEvent.click(screen.getByRole("tab", { name: "Comparer les modèles" }));

    expect(screen.getByText("Public cible")).toBeInTheDocument();
    expect(screen.getAllByText(/Exécutif/).length).toBeGreaterThan(0);
    expect(screen.getByText(/Canadien ATS/)).toBeInTheDocument();
  });
});
