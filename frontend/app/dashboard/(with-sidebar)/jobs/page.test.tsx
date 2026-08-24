import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { cvService } from "@/services/cv";
import { jobsService } from "@/services/jobs";
import { ApiError } from "@/types";
import type { CvListItem } from "@/types/cv";
import type { RecommendedJob } from "@/types/jobs";
import RecommendedJobsPage from "./page";

vi.mock("@/services/cv", () => ({
  cvService: { list: vi.fn() },
}));

vi.mock("@/services/jobs", () => ({
  jobsService: { getRecommended: vi.fn() },
}));

const olderCv: CvListItem = {
  id: 1,
  name: "Ancien CV",
  status: "draft",
  completeness_score: 40,
  updated_at: "2026-01-01T10:00:00.000Z",
};

const recentCv: CvListItem = {
  id: 2,
  name: "CV récent",
  status: "completed",
  completeness_score: 90,
  updated_at: "2026-02-01T10:00:00.000Z",
};

function makeJob(overrides: Partial<RecommendedJob>): RecommendedJob {
  return {
    job_title: "Développeur Python",
    company: "Acme",
    location: "Tunis",
    contract_type: "CDI",
    experience_level: "2-5 ans",
    education_level: null,
    category: "Développement",
    description_excerpt: "Backend Python, API REST.",
    required_skills: ["Python", "SQL", "Docker"],
    job_url: "https://example.test/job",
    publication_date: "2026-01-15",
    score: 80,
    matched_skills: ["Python", "SQL"],
    missing_skills: ["Docker"],
    reasons: ["2 compétences recherchées en commun : Python, SQL"],
    breakdown: { skills: 67, semantic: 60, experience: 100, education: 0, location: 100, title: 50 },
    ...overrides,
  };
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe("RecommendedJobsPage - CV absent", () => {
  it("affiche un CTA pour créer ou importer un CV plutôt que d'appeler l'endpoint de recommandation", async () => {
    vi.mocked(cvService.list).mockResolvedValue([]);

    render(<RecommendedJobsPage />);

    await screen.findByText(/Ajoutez ou complétez votre CV/);
    expect(screen.getByRole("link", { name: /Créer un nouveau CV/ })).toHaveAttribute("href", "/dashboard");
    expect(screen.getByRole("link", { name: /Importer mon ancien CV/ })).toHaveAttribute("href", "/cv/import");
    expect(jobsService.getRecommended).not.toHaveBeenCalled();
  });
});

describe("RecommendedJobsPage - chargement et affichage", () => {
  it("interroge les recommandations pour le CV le plus récemment modifié, pas le premier de la liste", async () => {
    vi.mocked(cvService.list).mockResolvedValue([olderCv, recentCv]);
    vi.mocked(jobsService.getRecommended).mockResolvedValue([makeJob({})]);

    render(<RecommendedJobsPage />);

    await waitFor(() => expect(jobsService.getRecommended).toHaveBeenCalledWith(recentCv.id));
  });

  it("affiche les offres dans l'ordre déjà trié reçu de l'API, avec le score visible", async () => {
    vi.mocked(cvService.list).mockResolvedValue([recentCv]);
    vi.mocked(jobsService.getRecommended).mockResolvedValue([
      makeJob({ job_title: "Développeur Python", company: "Acme", job_url: "u1", score: 91 }),
      makeJob({ job_title: "Data Analyst", company: "Beta", job_url: "u2", score: 40 }),
    ]);

    render(<RecommendedJobsPage />);

    const titles = await screen.findAllByRole("heading", { level: 3 });
    expect(titles.map((node) => node.textContent)).toEqual(["Développeur Python", "Data Analyst"]);
    expect(screen.getByText("91%")).toBeInTheDocument();
    expect(screen.getByText("40%")).toBeInTheDocument();
  });

  it("n'invente aucune compétence : seules celles de l'offre apparaissent", async () => {
    vi.mocked(cvService.list).mockResolvedValue([recentCv]);
    vi.mocked(jobsService.getRecommended).mockResolvedValue([
      makeJob({ required_skills: ["Python", "SQL", "Docker"], matched_skills: ["Python"], missing_skills: ["SQL", "Docker"] }),
    ]);

    render(<RecommendedJobsPage />);

    await screen.findByText("Python");
    expect(screen.getByText("SQL")).toBeInTheDocument();
    expect(screen.getByText("Docker")).toBeInTheDocument();
    expect(screen.queryByText("Kubernetes")).not.toBeInTheDocument();
  });

  it("affiche une erreur propre sans faire planter la page si le backend échoue", async () => {
    vi.mocked(cvService.list).mockResolvedValue([recentCv]);
    vi.mocked(jobsService.getRecommended).mockRejectedValue(
      new ApiError(503, { message: "Les offres d'emploi sont temporairement indisponibles." })
    );

    render(<RecommendedJobsPage />);

    await screen.findByText("Les offres d'emploi sont temporairement indisponibles.");
  });
});

describe("RecommendedJobsPage - filtres cote client", () => {
  it("le filtre par niveau de compatibilité masque les offres hors de la bande sélectionnée", async () => {
    vi.mocked(cvService.list).mockResolvedValue([recentCv]);
    vi.mocked(jobsService.getRecommended).mockResolvedValue([
      makeJob({ job_title: "Excellent Match Job", job_url: "u1", score: 90 }),
      makeJob({ job_title: "Faible Match Job", job_url: "u2", score: 20 }),
    ]);

    render(<RecommendedJobsPage />);

    await screen.findByText("Excellent Match Job");
    expect(screen.getByText("Faible Match Job")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Excellent match" }));

    expect(screen.getByText("Excellent Match Job")).toBeInTheDocument();
    expect(screen.queryByText("Faible Match Job")).not.toBeInTheDocument();
  });

  it("affiche un empty state quand aucune offre filtrée ne reste, sans perdre les données chargées", async () => {
    vi.mocked(cvService.list).mockResolvedValue([recentCv]);
    vi.mocked(jobsService.getRecommended).mockResolvedValue([makeJob({ score: 20 })]);

    render(<RecommendedJobsPage />);

    await screen.findByText("Développeur Python");
    fireEvent.click(screen.getByRole("tab", { name: "Excellent match" }));

    await screen.findByText(/Aucune offre suffisamment compatible/);
  });
});
