import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { ToastProvider } from "@/context/ToastContext";
import { cvTemplatesService } from "@/services/cvTemplates";
import { DEFAULT_DESIGN_SETTINGS, type Cv } from "@/types/cv";
import type { CvTemplate, TemplateAudienceGroup, TemplateRecommendation } from "@/types/cvTemplate";
import { TemplateStep } from "./TemplateStep";

const applyStyle = vi.fn().mockResolvedValue(undefined);

vi.mock("@/hooks/useCvEditor", () => ({
  useCvEditor: () => ({ cv: currentCv, applyStyle }),
}));

vi.mock("@/services/cvTemplates", () => ({
  cvTemplatesService: {
    list: vi.fn(),
    recommendation: vi.fn(),
    audienceGroups: vi.fn(),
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

// Miroir des groupes servis par `GET /cv-templates/audience-groups`.
const AUDIENCE_GROUPS: TemplateAudienceGroup[] = [
  {
    id: "early_career",
    label: "CV Étudiant",
    audience_kind: "student",
    description: "Études en cours, premier emploi, stage ou PFE, alternance, mission freelance.",
    audiences: ["student", "intern", "graduate", "apprentice", "junior", "freelance"],
    audience_labels: ["Étudiant", "Stage / PFE", "Jeune diplômé", "Alternant", "Profil junior", "Freelance"],
    display_order: 1,
  },
  {
    id: "experienced",
    label: "CV Professionnel",
    audience_kind: "professional",
    description: "Parcours confirmé, poste d'encadrement, recherche active ou candidature à l'international.",
    audiences: ["expert", "manager", "senior", "job_seeker", "international"],
    audience_labels: [
      "Expert confirmé",
      "Manager / Cadre",
      "Profil senior",
      "Recherche d'emploi",
      "Candidature internationale",
    ],
    display_order: 2,
  },
];

function makeTemplate(
  overrides: Partial<CvTemplate> & Pick<CvTemplate, "id" | "name" | "family" | "audience_groups">
): CvTemplate {
  return {
    slug: overrides.id,
    family_label:
      overrides.family === "executive" ? "Exécutif" : overrides.family === "ats_canadian" ? "Canadien ATS" : "Europass",
    description: "Description du modèle.",
    target_markets: ["FR"],
    audiences: [],
    audience_labels: [],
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

// Classification reelle du catalogue (cv_template_catalog.TEMPLATES).
const TEMPLATES: CvTemplate[] = [
  makeTemplate({
    id: "executive_classic",
    name: "Exécutif Classique",
    family: "executive",
    audiences: ["expert", "manager", "job_seeker"],
    audience_labels: ["Expert confirmé", "Manager / Cadre", "Recherche d'emploi"],
    audience_groups: ["experienced"],
    display_order: 1,
  }),
  makeTemplate({
    id: "executive_modern",
    name: "Exécutif Moderne",
    family: "executive",
    audiences: ["expert", "manager", "freelance"],
    audience_labels: ["Expert confirmé", "Manager / Cadre", "Freelance"],
    audience_groups: ["early_career", "experienced"],
    display_order: 2,
  }),
  makeTemplate({
    id: "executive_premium",
    name: "Exécutif Premium",
    family: "executive",
    audiences: ["senior", "expert", "manager"],
    audience_labels: ["Profil senior", "Expert confirmé", "Manager / Cadre"],
    audience_groups: ["experienced"],
    display_order: 3,
  }),
  makeTemplate({
    id: "ats_canadian_classic",
    name: "Canadien Classique ATS",
    family: "ats_canadian",
    ats_level: "safe",
    photo_allowed: false,
    target_markets: ["CA", "US"],
    audiences: ["job_seeker", "expert", "international"],
    audience_labels: ["Recherche d'emploi", "Expert confirmé", "Candidature internationale"],
    audience_groups: ["experienced"],
    display_order: 4,
  }),
  makeTemplate({
    id: "ats_canadian_modern",
    name: "Canadien Moderne ATS",
    family: "ats_canadian",
    ats_level: "safe",
    photo_allowed: false,
    target_markets: ["CA", "US"],
    audiences: ["job_seeker", "expert", "international"],
    audience_labels: ["Recherche d'emploi", "Expert confirmé", "Candidature internationale"],
    audience_groups: ["experienced"],
    display_order: 5,
  }),
  makeTemplate({
    id: "ats_canadian_minimal",
    name: "Canadien Minimal ATS",
    family: "ats_canadian",
    ats_level: "safe",
    photo_allowed: false,
    target_markets: ["CA", "US", "UK"],
    audiences: ["student", "intern", "graduate", "junior"],
    audience_labels: ["Étudiant", "Stage / PFE", "Jeune diplômé", "Profil junior"],
    audience_groups: ["early_career"],
    display_order: 6,
  }),
  makeTemplate({
    id: "europass_classic",
    name: "Europass Classique",
    family: "europass",
    audiences: ["student", "intern", "graduate", "apprentice"],
    audience_labels: ["Étudiant", "Stage / PFE", "Jeune diplômé", "Alternant"],
    audience_groups: ["early_career"],
    display_order: 7,
  }),
  makeTemplate({
    id: "europass_modern",
    name: "Europass Moderne",
    family: "europass",
    audiences: ["student", "graduate", "junior", "freelance"],
    audience_labels: ["Étudiant", "Jeune diplômé", "Profil junior", "Freelance"],
    audience_groups: ["early_career"],
    display_order: 8,
  }),
  makeTemplate({
    id: "europass_compact",
    name: "Europass Compact",
    family: "europass",
    audiences: ["expert", "job_seeker", "senior", "international"],
    audience_labels: ["Expert confirmé", "Recherche d'emploi", "Profil senior", "Candidature internationale"],
    audience_groups: ["experienced"],
    display_order: 9,
  }),
];

const EARLY_CAREER_NAMES = TEMPLATES.filter((t) => t.audience_groups.includes("early_career")).map((t) => t.name);
const EXPERIENCED_NAMES = TEMPLATES.filter((t) => t.audience_groups.includes("experienced")).map((t) => t.name);

function renderStep(overrides: Partial<Cv> = {}, recommendation: TemplateRecommendation | null = null) {
  currentCv = makeCv(overrides);
  vi.mocked(cvTemplatesService.list).mockResolvedValue(TEMPLATES);
  vi.mocked(cvTemplatesService.recommendation).mockResolvedValue(recommendation);
  vi.mocked(cvTemplatesService.audienceGroups).mockResolvedValue(AUDIENCE_GROUPS);
  return render(
    <ToastProvider>
      <TemplateStep />
    </ToastProvider>
  );
}

/** Noms des modèles réellement affichés dans la grille. */
function visibleTemplateNames(): string[] {
  return TEMPLATES.filter((template) => screen.queryByTestId(`template-card-${template.id}`) !== null).map(
    (template) => template.name
  );
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe("TemplateStep — bibliothèque", () => {
  it("affiche les 9 modèles du catalogue quand aucune catégorie n'est choisie", async () => {
    renderStep();

    for (const template of TEMPLATES) {
      expect(await screen.findByText(template.name)).toBeInTheDocument();
    }
    expect(screen.getByText("Tous les modèles")).toBeInTheDocument();
  });

  it("marque le modèle actuellement choisi comme sélectionné", async () => {
    renderStep({ template_id: "ats_canadian_classic" });
    await screen.findByText("Canadien Classique ATS");

    const card = screen.getByTestId("template-card-ats_canadian_classic");
    expect(within(card).getByText("✓ Modèle sélectionné")).toBeInTheDocument();
  });

  it("un clic sur Choisir applique le bon template_id", async () => {
    renderStep({ template_id: "europass_classic" });
    await screen.findByText("Exécutif Moderne");

    const card = screen.getByTestId("template-card-executive_modern");
    fireEvent.click(within(card).getByRole("button", { name: /Choisir le modèle Exécutif Moderne/ }));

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

  it("chaque carte annonce les profils recommandés du modèle", async () => {
    renderStep();
    await screen.findByText("Europass Classique");

    const card = screen.getByTestId("template-card-europass_classic");
    // Trois publics affiches, le quatrieme replie derriere "+1".
    expect(within(card).getByText("Étudiant • Stage / PFE • Jeune diplômé +1")).toBeInTheDocument();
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

describe("TemplateStep — catégories de profil", () => {
  it("Test 1 — « Étudiants / Freelancers / Stagiaires » ne montre que les modèles compatibles", async () => {
    renderStep();
    await screen.findByText("Exécutif Classique");

    fireEvent.click(screen.getByTestId("audience-group-early_career"));

    expect(visibleTemplateNames().sort()).toEqual([...EARLY_CAREER_NAMES].sort());
    // Aucun modele reserve aux profils confirmes ne subsiste.
    expect(screen.queryByTestId("template-card-executive_premium")).not.toBeInTheDocument();
    expect(screen.queryByTestId("template-card-europass_compact")).not.toBeInTheDocument();
  });

  it("Test 2 — « Experts / Job Seekers » ne montre que les modèles compatibles", async () => {
    renderStep();
    await screen.findByText("Exécutif Classique");

    fireEvent.click(screen.getByTestId("audience-group-experienced"));

    expect(visibleTemplateNames().sort()).toEqual([...EXPERIENCED_NAMES].sort());
    expect(screen.queryByTestId("template-card-europass_classic")).not.toBeInTheDocument();
    expect(screen.queryByTestId("template-card-ats_canadian_minimal")).not.toBeInTheDocument();
  });

  it("le filtrage se fait sur les données du catalogue, pas sur le nom du modèle", async () => {
    renderStep();
    await screen.findByText("Exécutif Moderne");

    fireEvent.click(screen.getByTestId("audience-group-early_career"));

    // "Exécutif Moderne" ne ressemble pas a un modele etudiant, mais il porte
    // le public "freelance" : c'est la donnee qui decide, pas le libelle.
    expect(screen.getByTestId("template-card-executive_modern")).toBeInTheDocument();
  });

  it("le bouton actif est explicitement marqué et annonce le titre des résultats", async () => {
    renderStep();
    await screen.findByText("Exécutif Classique");

    const button = screen.getByTestId("audience-group-experienced");
    fireEvent.click(button);

    expect(button).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByTestId("audience-group-early_career")).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByText(/Modèles adaptés à/)).toBeInTheDocument();
    expect(screen.getByTestId("results-group")).toHaveTextContent("CV Professionnel");
  });

  it("recliquer le groupe déjà actif le conserve (seul « Voir tous les modèles » réinitialise)", async () => {
    renderStep();
    await screen.findByText("Exécutif Classique");

    const button = screen.getByTestId("audience-group-early_career");
    fireEvent.click(button);
    expect(button).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(button);

    expect(button).toHaveAttribute("aria-pressed", "true");
    expect(visibleTemplateNames().sort()).toEqual([...EARLY_CAREER_NAMES].sort());
  });

  it("revenir à « Voir tous les modèles » réaffiche la bibliothèque complète", async () => {
    renderStep();
    await screen.findByText("Exécutif Classique");

    fireEvent.click(screen.getByTestId("audience-group-early_career"));
    expect(visibleTemplateNames()).toHaveLength(EARLY_CAREER_NAMES.length);

    fireEvent.click(screen.getByRole("button", { name: /Voir tous les modèles/ }));

    expect(visibleTemplateNames()).toHaveLength(TEMPLATES.length);
  });

  it("signale que le modèle en cours d'utilisation sort de la catégorie choisie", async () => {
    renderStep({ template_id: "executive_premium" });
    await screen.findByText("Exécutif Premium");

    fireEvent.click(screen.getByTestId("audience-group-early_career"));

    expect(screen.getByText(/ne fait pas partie de cette sélection/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Afficher tous les modèles" })).toBeInTheDocument();
  });

  it("propose de réinitialiser quand aucun modèle ne correspond aux filtres combinés", async () => {
    renderStep();
    await screen.findByText("Exécutif Classique");

    fireEvent.click(screen.getByTestId("audience-group-early_career"));
    fireEvent.click(screen.getByRole("button", { name: "Exécutif" }));
    // Exécutif ∩ early_career = "Exécutif Moderne" ; le filtre "Sans photo"
    // (photo_allowed: true sur ce modele) vide alors la selection.
    fireEvent.click(screen.getByLabelText("Sans photo"));

    expect(screen.getByText(/Aucun modèle ne correspond à cette sélection/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Réinitialiser les filtres" }));
    expect(visibleTemplateNames()).toHaveLength(TEMPLATES.length);
  });
});

describe("TemplateStep — robustesse", () => {
  it("reste utilisable si les catégories ne peuvent pas être chargées", async () => {
    currentCv = makeCv();
    vi.mocked(cvTemplatesService.list).mockResolvedValue(TEMPLATES);
    vi.mocked(cvTemplatesService.recommendation).mockResolvedValue(null);
    vi.mocked(cvTemplatesService.audienceGroups).mockRejectedValue(new Error("indisponible"));

    render(
      <ToastProvider>
        <TemplateStep />
      </ToastProvider>
    );

    // La bibliotheque s'affiche quand meme : le filtre par categorie est un
    // confort, pas une dependance du choix de modele.
    expect(await screen.findByText("Europass Classique")).toBeInTheDocument();
    expect(visibleTemplateNames()).toHaveLength(TEMPLATES.length);
    expect(screen.queryByText(/Pour quel type de profil/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Impossible de charger/)).not.toBeInTheDocument();
  });

  it("reste utilisable si la recommandation échoue (M09 : la recommandation est une aide, pas une condition d'affichage)", async () => {
    currentCv = makeCv();
    vi.mocked(cvTemplatesService.list).mockResolvedValue(TEMPLATES);
    vi.mocked(cvTemplatesService.recommendation).mockRejectedValue(new Error("indisponible"));
    vi.mocked(cvTemplatesService.audienceGroups).mockResolvedValue(AUDIENCE_GROUPS);

    render(
      <ToastProvider>
        <TemplateStep />
      </ToastProvider>
    );

    expect(await screen.findByText("Europass Classique")).toBeInTheDocument();
    expect(visibleTemplateNames()).toHaveLength(TEMPLATES.length);
    expect(screen.queryByText(/Impossible de charger/)).not.toBeInTheDocument();
    // Aucun badge "Recommandé" ne doit apparaitre sans recommandation, mais ce
    // n'est pas une erreur pour autant.
    expect(screen.queryByText(/Recommandé/)).not.toBeInTheDocument();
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
