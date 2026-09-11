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

// AiAssistantModal/SummarySection appellent le service IA au montage : hors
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

describe("CvEditorShell - validation avant progression", () => {
  it("bloque Suivant sur un CV vide et affiche les erreurs sous les champs concernés", async () => {
    renderShell(makeCv());

    fireEvent.click(await screen.findByRole("button", { name: "Suivant →" }));

    await screen.findAllByText("Ce champ est requis.");
    // Toujours sur la meme etape : aucune navigation n'a eu lieu.
    expect(screen.getByRole("heading", { name: "Informations personnelles" })).toBeInTheDocument();
  });

  it("laisse passer des que prenom/nom/email sont valides", async () => {
    renderShell(makeCv());
    await screen.findByLabelText("Prénom");

    fireEvent.change(screen.getByLabelText("Prénom"), { target: { value: "Camille" } });
    fireEvent.blur(screen.getByLabelText("Prénom"));
    fireEvent.change(screen.getByLabelText("Nom"), { target: { value: "Moreau" } });
    fireEvent.blur(screen.getByLabelText("Nom"));
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "camille@example.com" } });
    fireEvent.blur(screen.getByLabelText("Email"));

    fireEvent.click(screen.getByRole("button", { name: "Suivant →" }));

    await screen.findByRole("heading", { name: "Profil professionnel" });
  });
});

describe("CvEditorShell - conservation des donnees", () => {
  it("Précédent ne perd pas les champs deja saisis sur l'etape precedente", async () => {
    renderShell(makeCv());
    await screen.findByLabelText("Prénom");

    fireEvent.change(screen.getByLabelText("Prénom"), { target: { value: "Camille" } });
    fireEvent.blur(screen.getByLabelText("Prénom"));
    fireEvent.change(screen.getByLabelText("Nom"), { target: { value: "Moreau" } });
    fireEvent.blur(screen.getByLabelText("Nom"));
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "camille@example.com" } });
    fireEvent.blur(screen.getByLabelText("Email"));
    fireEvent.change(screen.getByLabelText("Titre professionnel"), { target: { value: "Développeuse" } });
    fireEvent.blur(screen.getByLabelText("Titre professionnel"));

    fireEvent.click(screen.getByRole("button", { name: "Suivant →" }));
    await screen.findByRole("heading", { name: "Profil professionnel" });

    fireEvent.click(screen.getByRole("button", { name: "← Précédent" }));

    const headline = await screen.findByLabelText("Titre professionnel");
    expect(headline).toHaveValue("Développeuse");
    expect(screen.getByLabelText("Prénom")).toHaveValue("Camille");
  });
});

describe("CvEditorShell - stepper", () => {
  it("le clic direct sur une etape du stepper reste libre (navigation non bloquee)", async () => {
    renderShell(makeCv());

    const stepperNav = await screen.findByRole("navigation", { name: "Étapes de création du CV" });
    fireEvent.click(within(stepperNav).getByText("Compétences"));

    await screen.findByRole("heading", { name: "Compétences" });
  });

  it("reprend un CV deja rempli sur la premiere etape incomplete, pas toujours sur 'personal'", async () => {
    renderShell(
      makeCv({
        first_name: "Camille",
        last_name: "Moreau",
        email: "camille@example.com",
        professional_summary: "Développeuse Full Stack avec 5 ans d'expérience en France.",
      })
    );

    // personal + summary deja complets -> reprise sur experiences.
    await screen.findByRole("heading", { name: "Expériences professionnelles" });
  });
});

describe("CvEditorShell - dernier pas de saisie et aperçu final", () => {
  // "Modèle de CV" est desormais la derniere etape de saisie, juste avant
  // "Aperçu final" (voir plan4.md §6) : "Autres sections" precede maintenant
  // "Modèle de CV" et affiche donc "Suivant →", pas "Voir mon CV →".
  it("affiche 'Voir mon CV' sur la derniere etape de saisie (Modèle de CV)", async () => {
    renderShell(makeCv());
    const stepperNav = await screen.findByRole("navigation", { name: "Étapes de création du CV" });
    fireEvent.click(within(stepperNav).getByText("Modèle de CV"));

    await screen.findByRole("button", { name: "Voir mon CV →" });
    expect(screen.queryByRole("button", { name: "Suivant →" })).not.toBeInTheDocument();
  });

  it("'Voir mon CV' mene a l'apercu final avec le document complet", async () => {
    const cv = makeCv({ first_name: "Camille", last_name: "Moreau", email: "camille@example.com" });
    renderShell(cv);
    const stepperNav = await screen.findByRole("navigation", { name: "Étapes de création du CV" });
    fireEvent.click(within(stepperNav).getByText("Modèle de CV"));

    fireEvent.click(await screen.findByRole("button", { name: "Voir mon CV →" }));

    await screen.findByRole("heading", { name: "Aperçu final" });
    expect(screen.getByRole("button", { name: "Finaliser mon CV" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Télécharger" })).toBeInTheDocument();
  });

  it("« Modifier mes informations » depuis l'apercu revient a la derniere etape de saisie", async () => {
    renderShell(makeCv());
    const stepperNav = await screen.findByRole("navigation", { name: "Étapes de création du CV" });
    fireEvent.click(within(stepperNav).getByText("Modèle de CV"));
    fireEvent.click(await screen.findByRole("button", { name: "Voir mon CV →" }));
    await screen.findByRole("heading", { name: "Aperçu final" });

    fireEvent.click(screen.getByRole("button", { name: "Modifier mes informations" }));

    await screen.findByRole("heading", { name: "Modèle de CV" });
  });

  it("« Finaliser mon CV » enregistre le statut completed et retourne au tableau de bord", async () => {
    renderShell(makeCv());
    const stepperNav = await screen.findByRole("navigation", { name: "Étapes de création du CV" });
    fireEvent.click(within(stepperNav).getByText("Modèle de CV"));
    fireEvent.click(await screen.findByRole("button", { name: "Voir mon CV →" }));
    await screen.findByRole("heading", { name: "Aperçu final" });

    fireEvent.click(screen.getByRole("button", { name: "Finaliser mon CV" }));

    await waitFor(() => expect(cvService.update).toHaveBeenCalledWith(42, { status: "completed" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/dashboard"));
  });
});
