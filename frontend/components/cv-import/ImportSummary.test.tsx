import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "@/context/ToastContext";
import { cvService } from "@/services/cv";
import type { Cv } from "@/types/cv";
import type { CvImportDraft } from "@/types/cvImport";
import { readImportFieldWarnings } from "@/utils/cvImportConfidence";
import { ImportSummary } from "./ImportSummary";

// Preuve de bout en bout que l'import rejoint EXACTEMENT le pipeline de la
// creation manuelle (mêmes appels `create`/`update`/`replace*` que l'editeur),
// et non un second chemin d'ecriture parallele — c'etait jusqu'ici le seul
// maillon de la chaine import -> editeur sans couverture de test (audit du
// 2026-09-05).

const push = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
}));

vi.mock("@/services/cv", () => ({
  cvService: {
    create: vi.fn(),
    update: vi.fn(),
    replaceExperiences: vi.fn(),
    replaceEducation: vi.fn(),
    replaceSkills: vi.fn(),
    replaceLanguages: vi.fn(),
    replaceCertifications: vi.fn(),
    replaceProjects: vi.fn(),
    replaceCustomSections: vi.fn(),
    uploadPhoto: vi.fn(),
  },
}));

function draft(overrides: Partial<CvImportDraft> = {}): CvImportDraft {
  return {
    personal_info: {},
    professional_summary: null,
    experiences: [],
    education: [],
    skills: [],
    languages: [],
    certifications: [],
    projects: [],
    raw_text: "",
    ai_structured: true,
    warnings: [],
    ...overrides,
  };
}

function renderSummary(importDraft: CvImportDraft) {
  return render(
    <ToastProvider>
      <ImportSummary draft={importDraft} onStartOver={vi.fn()} />
    </ToastProvider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  sessionStorage.clear();
  vi.mocked(cvService.create).mockResolvedValue({ id: 99 } as Cv);
  vi.mocked(cvService.update).mockResolvedValue({ id: 99 } as Cv);
  vi.mocked(cvService.replaceExperiences).mockImplementation(async (_id, items) => items);
  vi.mocked(cvService.replaceEducation).mockImplementation(async (_id, items) => items);
  vi.mocked(cvService.replaceSkills).mockImplementation(async (_id, items) => items);
  vi.mocked(cvService.replaceLanguages).mockImplementation(async (_id, items) => items);
  vi.mocked(cvService.replaceCertifications).mockImplementation(async (_id, items) => items);
  vi.mocked(cvService.replaceProjects).mockImplementation(async (_id, items) => items);
  vi.mocked(cvService.replaceCustomSections).mockImplementation(async (_id, items) => items);
});

describe("ImportSummary - photo détectée dans le CV", () => {
  const PHOTO = "data:image/jpeg;base64,/9j/4AAQ";

  async function continueToCv() {
    fireEvent.click(await screen.findByRole("button", { name: "Continuer vers mon CV" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/dashboard/99?section=review"));
  }

  it("montre la photo et l'enregistre avec le CV, en JPEG, via le même endpoint que l'éditeur", async () => {
    vi.mocked(cvService.uploadPhoto).mockResolvedValue("/api/uploads/cv_photos/x.jpg");
    renderSummary(draft({ photo_data_url: PHOTO }));

    expect(screen.getByRole("img", { name: /photo détectée/i })).toHaveAttribute("src", PHOTO);
    await continueToCv();

    expect(cvService.uploadPhoto).toHaveBeenCalledTimes(1);
    const [cvId, file] = vi.mocked(cvService.uploadPhoto).mock.calls[0];
    expect(cvId).toBe(99);
    expect(file.type).toBe("image/jpeg");
    expect(file.size).toBe(6); // 8 caracteres base64
  });

  it("n'envoie rien si le candidat décoche la photo", async () => {
    renderSummary(draft({ photo_data_url: PHOTO }));

    fireEvent.click(screen.getByRole("checkbox", { name: /utiliser cette photo/i }));
    await continueToCv();

    expect(cvService.uploadPhoto).not.toHaveBeenCalled();
  });

  it("n'affiche rien et n'envoie rien pour un CV sans photo", async () => {
    renderSummary(draft());

    expect(screen.queryByRole("img", { name: /photo détectée/i })).not.toBeInTheDocument();
    await continueToCv();

    expect(cvService.uploadPhoto).not.toHaveBeenCalled();
  });

  it("un échec d'envoi de la photo n'empêche pas d'aller au CV déjà créé", async () => {
    vi.mocked(cvService.uploadPhoto).mockRejectedValue(new Error("échec"));
    renderSummary(draft({ photo_data_url: PHOTO }));

    await continueToCv();

    expect(await screen.findByText(/photo n'a pas pu être enregistrée/i)).toBeInTheDocument();
  });
});

describe("ImportSummary - passage vers l'editeur (meme pipeline que la creation manuelle)", () => {
  it("cree le CV, persiste les sections mappees via les memes endpoints que l'editeur, puis redirige vers l'apercu", async () => {
    const source = draft({
      personal_info: { first_name: "Camille", last_name: "Moreau", email: "camille@example.com" },
      experiences: [{ job_title: "Développeuse", company: "Tunisie Telecom", is_current: true }],
    });

    renderSummary(source);
    fireEvent.click(await screen.findByRole("button", { name: "Continuer vers mon CV" }));

    await waitFor(() => expect(push).toHaveBeenCalledWith("/dashboard/99?section=review"));

    expect(cvService.create).toHaveBeenCalledTimes(1);
    expect(cvService.update).toHaveBeenCalledWith(
      99,
      expect.objectContaining({ first_name: "Camille", last_name: "Moreau", email: "camille@example.com" })
    );
    expect(cvService.replaceExperiences).toHaveBeenCalledWith(
      99,
      expect.arrayContaining([expect.objectContaining({ job_title: "Développeuse", company: "Tunisie Telecom" })])
    );
  });

  it("stocke un avertissement de confiance realigne sur le bon element quand une preuve est peu fiable", async () => {
    const source = draft({
      personal_info: { first_name: "Camille" },
      // La 1ere experience est incomplete (retiree par le mapping) : la preuve
      // a l'indice [1] du brouillon doit donc finir sur la 1ere (et seule)
      // entree du tableau persiste, pas etre perdue ni mal attribuee.
      experiences: [
        { job_title: "", company: "Incomplète", is_current: false },
        { job_title: "Développeuse", company: "Tunisie Telecom", is_current: true },
      ],
      field_evidence: {
        "$.experiences[1].company": { source_text: "Tunisie Telecom", interpretation_confidence: 0.55 },
      },
    });

    renderSummary(source);
    fireEvent.click(await screen.findByRole("button", { name: "Continuer vers mon CV" }));

    await waitFor(() => expect(push).toHaveBeenCalled());

    const persisted = vi.mocked(cvService.replaceExperiences).mock.calls[0][1];
    expect(persisted).toHaveLength(1);

    const warnings = readImportFieldWarnings(99);
    expect(warnings?.experiences).toEqual([persisted[0].client_id]);
  });

  it("ne stocke aucun avertissement quand l'extraction ne comporte aucune preuve peu fiable", async () => {
    const source = draft({ personal_info: { first_name: "Camille" } });

    renderSummary(source);
    fireEvent.click(await screen.findByRole("button", { name: "Continuer vers mon CV" }));

    await waitFor(() => expect(push).toHaveBeenCalled());

    expect(readImportFieldWarnings(99)).toBeNull();
  });
});
