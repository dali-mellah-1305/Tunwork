import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { ToastProvider } from "@/context/ToastContext";
import { CvEditorProvider } from "@/context/CvEditorContext";
import { cvService } from "@/services/cv";
import { cvVersionService } from "@/services/cvVersions";
import { DEFAULT_DESIGN_SETTINGS, DEFAULT_TEMPLATE_ID, type Cv } from "@/types/cv";
import { CvEditorShell } from "./CvEditorShell";

const push = vi.fn();
const replace = vi.fn();

vi.mock("@/components/cv-preview/CvPreviewStage", () => ({ CvPreviewStage: ({ children }: { children: React.ReactNode }) => <div>{children}</div> }));
vi.mock("@/components/cv-preview/CvDocument", () => ({ CvDocument: ({ cv }: { cv: Cv }) => <div data-testid="live-preview">{cv.headline}</div> }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace }),
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock("@/services/cv", () => ({
  cvService: {
    get: vi.fn(),
    update: vi.fn(),
    replaceExperiences: vi.fn(),
    replaceEducation: vi.fn(),
    replaceSkills: vi.fn(),
    replaceLanguages: vi.fn(),
    replaceCertifications: vi.fn(),
    replaceProjects: vi.fn(),
    replaceCustomSections: vi.fn(),
    analyzeAts: vi.fn(),
  },
}));

// L'editeur relit l'etat Annuler/Retablir au montage : hors sujet pour ces
// tests de navigation, et sans mock la requete partirait vraiment.
vi.mock("@/services/cvVersions", () => ({
  cvVersionService: {
    history: vi.fn(),
    undo: vi.fn(),
    redo: vi.fn(),
    applyProposals: vi.fn(),
    validateProposals: vi.fn(),
    snapshot: vi.fn(),
    restore: vi.fn(),
    setPinned: vi.fn(),
    diff: vi.fn(),
  },
}));

// SummarySection appelle le service IA au montage : hors
// sujet pour ces tests de navigation, on le neutralise pour eviter des
// requetes non pertinentes et des actes async parasites.
vi.mock("@/services/ai", () => ({
  aiService: {
    generateSummary: vi.fn(),
    generateExperienceDescription: vi.fn(),
  },
}));

// TemplateStep (etape "Modèle de CV") charge le catalogue au montage : hors
// sujet pour ces tests de navigation entre etapes.
vi.mock("@/services/cvTemplates", () => ({
  cvTemplatesService: {
    list: vi.fn().mockResolvedValue([]),
    recommendation: vi.fn().mockResolvedValue(null),
    audienceGroups: vi.fn().mockResolvedValue([]),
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

function renderShell(cv: Cv) {
  vi.mocked(cvService.get).mockResolvedValue(cv);
  return render(
    <ToastProvider>
      <CvEditorProvider cvId={cv.id}>
        <CvEditorShell />
      </CvEditorProvider>
    </ToastProvider>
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
  vi.mocked(cvService.update).mockResolvedValue(makeCv());
  vi.mocked(cvService.replaceExperiences).mockResolvedValue([]);
  vi.mocked(cvService.replaceEducation).mockResolvedValue([]);
  vi.mocked(cvService.replaceSkills).mockResolvedValue([]);
  vi.mocked(cvService.replaceLanguages).mockResolvedValue([]);
  vi.mocked(cvService.replaceCertifications).mockResolvedValue([]);
  vi.mocked(cvService.replaceProjects).mockResolvedValue([]);
  vi.mocked(cvService.replaceCustomSections).mockResolvedValue([]);
});

describe("Créateur intégré - navigation et aperçu", () => {
  it("affiche le générateur, les sections natives et l’aperçu en direct", async () => {
    renderShell(makeCv());
    expect(await screen.findByRole("heading", { name: "Créez votre CV avec l’IA" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Générer mon CV" })).toBeDisabled();
    expect(screen.getByTestId("live-preview")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Votre parcours et le poste recherché"), { target: { value: "Développeuse Python depuis 2020." } });
    expect(screen.getByRole("button", { name: "Générer mon CV" })).toBeEnabled();
  });
  it("conserve les modifications quand on change de section", async () => {
    renderShell(makeCv());
    const field = await screen.findByLabelText("Titre professionnel");
    fireEvent.change(field, { target: { value: "Développeuse" } });
    fireEvent.blur(field);
    const nav = screen.getByRole("navigation", { name: "Sections du CV" });
    fireEvent.click(within(nav).getByText("Compétences"));
    expect(await screen.findByRole("heading", { name: "Compétences" })).toBeInTheDocument();
    fireEvent.click(within(nav).getByText("Informations personnelles"));
    expect(await screen.findByLabelText("Titre professionnel")).toHaveValue("Développeuse");
    expect(screen.getByTestId("live-preview")).toHaveTextContent("Développeuse");
  });
  it("bascule entre aperçu seul et éditeur sans changer le CV", async () => {
    renderShell(makeCv({ headline: "Architecte" }));
    fireEvent.click(await screen.findByRole("button", { name: "Aperçu seul" }));
    expect(screen.queryByLabelText("Titre professionnel")).not.toBeInTheDocument();
    expect(screen.getByTestId("live-preview")).toHaveTextContent("Architecte");
    fireEvent.click(screen.getByRole("button", { name: "Éditeur seul" }));
    expect(screen.getByLabelText("Titre professionnel")).toHaveValue("Architecte");
    expect(screen.queryByTestId("live-preview")).not.toBeInTheDocument();
  });
});
