import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { cvImproveService } from "@/services/cvImprove";
import type { Cv, DesignSettings } from "@/types/cv";
import { TemplatePreviewModal } from "./TemplatePreviewModal";

vi.mock("@/services/cvImprove", () => ({
  cvImproveService: { previewStyle: vi.fn() },
}));

// Reglages COURANTS du CV : volontairement ceux d'un modele une colonne sobre,
// pour qu'un apercu qui les conserverait a tort soit immediatement visible.
const CURRENT_DESIGN: DesignSettings = {
  visual_style: "default",
  columns: 1,
  layout: "single",
  primary_color: "#000000",
  show_timeline: false,
};

// Preset renvoye par le serveur pour "Exécutif Moderne" : colonne laterale,
// frise, teinte propre au modele (cv_template_catalog.TEMPLATES).
const EXECUTIVE_MODERN_DESIGN: DesignSettings = {
  visual_style: "default",
  columns: 2,
  layout: "sidebar",
  primary_color: "#0F766E",
  accent_color: "#14B8A6",
  show_timeline: true,
};

// Preset de "Europass Moderne" : bandeau d'en-tete, une colonne.
const EUROPASS_MODERN_DESIGN: DesignSettings = {
  visual_style: "default",
  columns: 1,
  layout: "header_band",
  primary_color: "#0369A1",
};

const cv: Cv = {
  id: 42,
  name: "Mon CV",
  status: "draft",
  language: "fr",
  first_name: "Camille",
  last_name: "Exemple",
  email: "camille@example.test",
  other_links: [],
  visible_optional_fields: [],
  design_settings: CURRENT_DESIGN,
  template_id: "europass_classic",
  sections_order: ["summary", "experiences", "education", "skills", "languages"],
  hidden_sections: [],
  experiences: [
    {
      client_id: "exp-1",
      job_title: "Développeuse",
      company: "Société Exemple",
      is_current: true,
    },
  ],
  education_entries: [],
  skills: [{ client_id: "skill-1", name: "Python", category: "technique" }],
  languages: [{ client_id: "lang-1", name: "Espagnol", level_scale: "cecrl", level: "B2" }],
  certifications: [],
  projects: [],
  custom_sections: [],
  completeness_score: 0,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

beforeEach(() => {
  vi.clearAllMocks();
});

describe("TemplatePreviewModal — fidélité de l'aperçu", () => {
  it("Test 3 — l'aperçu applique le preset du modèle demandé, pas les réglages courants du CV", async () => {
    vi.mocked(cvImproveService.previewStyle).mockResolvedValue(EXECUTIVE_MODERN_DESIGN);

    // `baseElement` et non `container` : la modale est rendue dans un portail
    // attache a `document.body`.
    const { baseElement } = render(
      <TemplatePreviewModal
        cv={cv}
        templateId="executive_modern"
        templateName="Exécutif Moderne"
        onClose={() => {}}
      />
    );

    expect(cvImproveService.previewStyle).toHaveBeenCalledWith(42, "executive_modern");

    // Colonne laterale : elle ne peut apparaitre que si `layout: "sidebar"`
    // du preset a bien remplace le `layout: "single"` du CV.
    const sidebar = await waitFor(() => {
      const node = baseElement.querySelector("aside");
      expect(node).not.toBeNull();
      return node!;
    });
    expect(sidebar).toHaveTextContent("Python");
  });

  it("Test 4 — changer de modèle change l'aperçu, sans rendu générique intermédiaire", async () => {
    vi.mocked(cvImproveService.previewStyle).mockResolvedValue(EXECUTIVE_MODERN_DESIGN);

    const { baseElement, rerender } = render(
      <TemplatePreviewModal cv={cv} templateId="executive_modern" templateName="Exécutif Moderne" onClose={() => {}} />
    );
    await waitFor(() => expect(baseElement.querySelector("aside")).not.toBeNull());

    vi.mocked(cvImproveService.previewStyle).mockResolvedValue(EUROPASS_MODERN_DESIGN);
    rerender(
      <TemplatePreviewModal cv={cv} templateId="europass_modern" templateName="Europass Moderne" onClose={() => {}} />
    );

    expect(cvImproveService.previewStyle).toHaveBeenLastCalledWith(42, "europass_modern");
    // Le gabarit Europass n'a pas de colonne laterale : l'ancien rendu ne
    // doit pas survivre au changement de modele.
    await waitFor(() => expect(baseElement.querySelector("aside")).toBeNull());
    expect(screen.getByText("Aperçu — Europass Moderne")).toBeInTheDocument();
  });

  it("n'affiche ni page blanche ni document figé pendant le chargement du modèle", () => {
    vi.mocked(cvImproveService.previewStyle).mockReturnValue(new Promise(() => {}));

    render(
      <TemplatePreviewModal cv={cv} templateId="europass_modern" templateName="Europass Moderne" onClose={() => {}} />
    );

    expect(screen.getByRole("status", { name: "Chargement de l'aperçu" })).toBeInTheDocument();
    expect(screen.queryByText("Camille Exemple")).not.toBeInTheDocument();
  });

  it("affiche un message d'erreur exploitable si le modèle ne peut pas être chargé", async () => {
    vi.mocked(cvImproveService.previewStyle).mockRejectedValue(new Error("réseau"));

    render(
      <TemplatePreviewModal cv={cv} templateId="europass_modern" templateName="Europass Moderne" onClose={() => {}} />
    );

    expect(await screen.findByText(/n'a pas pu être chargé/)).toBeInTheDocument();
  });

  it("« Réessayer » relance la même requête et affiche l'aperçu si elle réussit cette fois", async () => {
    vi.mocked(cvImproveService.previewStyle).mockRejectedValueOnce(new Error("réseau"));

    render(
      <TemplatePreviewModal cv={cv} templateId="europass_modern" templateName="Europass Moderne" onClose={() => {}} />
    );

    expect(await screen.findByText(/n'a pas pu être chargé/)).toBeInTheDocument();

    vi.mocked(cvImproveService.previewStyle).mockResolvedValueOnce(EUROPASS_MODERN_DESIGN);
    fireEvent.click(screen.getByRole("button", { name: "Réessayer" }));

    expect(await screen.findByText("Camille Exemple")).toBeInTheDocument();
    expect(cvImproveService.previewStyle).toHaveBeenCalledTimes(2);
  });

  it("ne rend rien tant qu'aucun modèle n'est demandé", () => {
    render(<TemplatePreviewModal cv={cv} templateId={null} onClose={() => {}} />);

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(cvImproveService.previewStyle).not.toHaveBeenCalled();
  });
});
