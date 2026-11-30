import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "@/context/ToastContext";
import { coverLettersService } from "@/services/coverLetters";
import { cvService } from "@/services/cv";
import { jobOffersService } from "@/services/jobOffers";
import { ApiError } from "@/types";
import type { CoverLetter } from "@/types/coverLetter";
import { saveBlob } from "@/utils/coverLetter";
import { CoverLetterWizard } from "./CoverLetterWizard";

vi.mock("@/services/coverLetters", () => ({
  coverLettersService: { generate: vi.fn(), refine: vi.fn(), update: vi.fn(), export: vi.fn() },
}));
vi.mock("@/services/cv", () => ({ cvService: { list: vi.fn() } }));
vi.mock("@/services/jobOffers", () => ({ jobOffersService: { get: vi.fn() } }));
vi.mock("@/utils/coverLetter", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/utils/coverLetter")>()),
  saveBlob: vi.fn(),
}));

const LETTER: CoverLetter = {
  id: 5,
  cv_id: 1,
  job_offer_id: null,
  job_title: "Ingénieur logiciel",
  company_name: "Globex",
  company_location: "Sfax",
  job_source_url: "https://www.tunijobs.com/jobs/1",
  letter_type: "spontaneous",
  tone: "professional",
  language: "fr",
  length: "standard",
  motivation: null,
  additional_instructions: null,
  sender: { full_name: "Camille Moreau", email: "camille@example.com" },
  subject: "Candidature spontanée",
  salutation: "Madame, Monsieur,",
  body: "Premier paragraphe généré.\n\nSecond paragraphe généré.",
  closing: "Cordialement,",
  created_at: "2026-11-26T10:00:00Z",
  updated_at: "2026-11-26T10:00:00Z",
};
const QUOTA = { limit: 3, remaining: 2, next_available_at: null };

function renderWizard(props: Parameters<typeof CoverLetterWizard>[0] = {}) {
  return render(
    <ToastProvider>
      <CoverLetterWizard {...props} />
    </ToastProvider>
  );
}

/** Remplit le poste (candidature spontanee) et avance jusqu'a l'etape de generation. */
async function goToGenerateStep() {
  fireEvent.change(await screen.findByLabelText("Poste visé"), { target: { value: "Ingénieur logiciel" } });
  await waitFor(() => expect(screen.getByLabelText("CV utilisé pour la lettre")).toHaveValue("1"));
  fireEvent.click(screen.getByRole("button", { name: "Continuer" }));
  fireEvent.click(await screen.findByRole("button", { name: "Continuer" }));
  await screen.findByRole("heading", { name: "Génération par IA" });
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(cvService.list).mockResolvedValue([
    { id: 1, name: "Mon CV", status: "draft", completeness_score: 50, updated_at: "2026-11-01T00:00:00Z" },
  ]);
  Object.assign(navigator, { clipboard: { writeText: vi.fn().mockResolvedValue(undefined) } });
});

describe("CoverLetterWizard - etapes 1 a 3", () => {
  it("exige le poste (candidature spontanee) avant de continuer", async () => {
    renderWizard();
    await waitFor(() => expect(screen.getByLabelText("CV utilisé pour la lettre")).toHaveValue("1"));

    fireEvent.click(screen.getByRole("button", { name: "Continuer" }));

    expect(await screen.findByText("Indiquez le poste visé.")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Personnalisation" })).not.toBeInTheDocument();
  });

  it("preremplit l'offre de la base et deduit le type de lettre du contrat", async () => {
    vi.mocked(jobOffersService.get).mockResolvedValue({
      id: 9,
      title: "Stage développement web",
      company_name: "ACME",
      description_html: null,
      category: null,
      location: "Tunis",
      contract_type: "Stage",
      experience_level: null,
      education_level: null,
      skills: ["React", "Node.js"],
      publication_date: null,
      expiration_date: null,
      source: "tunijobs",
      source_url: "https://example.com/9",
      status: "ACTIVE",
    });

    renderWizard({ params: { jobId: 9 } });

    expect(await screen.findByText("Stage développement web")).toBeInTheDocument();
    expect(screen.getByText("ACME")).toBeInTheDocument();
    expect(screen.getByText("React")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByLabelText("CV utilisé pour la lettre")).toHaveValue("1"));
    fireEvent.click(screen.getByRole("button", { name: "Continuer" }));
    expect(await screen.findByLabelText("Type de lettre")).toHaveValue("internship");
  });

  it("propose une saisie manuelle quand l'offre n'existe plus", async () => {
    vi.mocked(jobOffersService.get).mockRejectedValue(new ApiError(404, { message: "Offre introuvable." }));

    renderWizard({ params: { jobId: 404 } });

    expect(await screen.findByText(/Cette offre n’est plus disponible/)).toBeInTheDocument();
    expect(screen.getByLabelText("Poste visé")).toBeInTheDocument();
  });
});

describe("CoverLetterWizard - generation", () => {
  it("n'envoie qu'une requete malgre un double clic et affiche l'etat de generation", async () => {
    let resolve: (value: unknown) => void = () => undefined;
    vi.mocked(coverLettersService.generate).mockReturnValue(new Promise((r) => (resolve = r)) as never);
    renderWizard();
    await goToGenerateStep();

    const button = screen.getByRole("button", { name: "Générer ma lettre de motivation" });
    fireEvent.click(button);
    fireEvent.click(button);

    expect(await screen.findByText(/Rédaction de votre lettre en cours/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Génération en cours/ })).toBeDisabled();
    expect(coverLettersService.generate).toHaveBeenCalledTimes(1);
    expect(coverLettersService.generate).toHaveBeenCalledWith(
      expect.objectContaining({ cv_id: 1, job_title: "Ingénieur logiciel", letter_type: "spontaneous", letter_id: null })
    );

    resolve({ letter: LETTER, quota: QUOTA });
    expect(await screen.findByRole("heading", { name: "Prévisualisation et modification" })).toBeInTheDocument();
    expect(screen.getByLabelText("Objet")).toHaveValue("Candidature spontanée");
  });

  it("affiche l'erreur du quota sans perdre la saisie", async () => {
    vi.mocked(coverLettersService.generate).mockRejectedValue(
      new ApiError(429, { message: "Limite de génération atteinte. Votre prochaine génération sera disponible à partir de 14:30." })
    );
    renderWizard();
    await goToGenerateStep();

    fireEvent.click(screen.getByRole("button", { name: "Générer ma lettre de motivation" }));

    expect(await screen.findByText(/Limite de génération atteinte/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retour" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Retour" }));
    fireEvent.click(await screen.findByRole("button", { name: "Retour" }));
    expect(await screen.findByLabelText("Poste visé")).toHaveValue("Ingénieur logiciel");
  });
});

describe("CoverLetterWizard - edition et export", () => {
  it("signale les modifications et enregistre la version modifiee", async () => {
    vi.mocked(coverLettersService.update).mockImplementation(async (_id, content) => ({ ...LETTER, ...content }));
    renderWizard({ initialLetter: LETTER });

    expect(screen.getByText("Version enregistrée")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Enregistrer" })).toBeDisabled();

    fireEvent.change(screen.getByLabelText("Corps de la lettre"), { target: { value: "Texte modifié à la main." } });
    expect(screen.getByText("Modifications non enregistrées")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer" }));

    await waitFor(() =>
      expect(coverLettersService.update).toHaveBeenCalledWith(5, expect.objectContaining({ body: "Texte modifié à la main." }))
    );
    expect(await screen.findByText("Version enregistrée")).toBeInTheDocument();
  });

  it("refuse d'enregistrer un champ vide", async () => {
    renderWizard({ initialLetter: LETTER });

    fireEvent.change(screen.getByLabelText("Objet"), { target: { value: "  " } });
    fireEvent.click(screen.getByRole("button", { name: "Continuer vers l’export" }));

    expect(await screen.findByText("L’objet ne peut pas être vide.")).toBeInTheDocument();
    expect(coverLettersService.update).not.toHaveBeenCalled();
  });

  it("retouche le texte courant avec l'IA puis permet d'annuler", async () => {
    vi.mocked(coverLettersService.refine).mockResolvedValue({ body: "Version raccourcie." });
    renderWizard({ initialLetter: LETTER });

    fireEvent.change(screen.getByLabelText("Corps de la lettre"), { target: { value: "Texte courant édité." } });
    fireEvent.click(screen.getByRole("button", { name: "Raccourcir" }));

    await waitFor(() =>
      expect(coverLettersService.refine).toHaveBeenCalledWith(5, { action: "shorten", tone: undefined, body: "Texte courant édité." })
    );
    await waitFor(() => expect(screen.getByLabelText("Corps de la lettre")).toHaveValue("Version raccourcie."));

    fireEvent.click(screen.getByRole("button", { name: "Annuler la dernière retouche" }));
    expect(screen.getByLabelText("Corps de la lettre")).toHaveValue("Texte courant édité.");
  });

  it("demande confirmation avant de remplacer des modifications par une regeneration", async () => {
    vi.mocked(coverLettersService.generate).mockResolvedValue({ letter: LETTER, quota: QUOTA });
    vi.mocked(cvService.list).mockResolvedValue([
      { id: 1, name: "Mon CV", status: "draft", completeness_score: 50, updated_at: "2026-11-01T00:00:00Z" },
    ]);
    renderWizard({ initialLetter: LETTER });
    await waitFor(() => expect(cvService.list).toHaveBeenCalled());

    fireEvent.change(screen.getByLabelText("Corps de la lettre"), { target: { value: "Mes modifications." } });
    fireEvent.click(screen.getByRole("button", { name: "Régénérer" }));

    expect(await screen.findByText("Remplacer vos modifications ?")).toBeInTheDocument();
    expect(coverLettersService.generate).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Régénérer quand même" }));

    await waitFor(() => expect(coverLettersService.generate).toHaveBeenCalledWith(expect.objectContaining({ letter_id: 5 })));
  });

  it("enregistre d'abord la version modifiee puis telecharge le fichier", async () => {
    const order: string[] = [];
    vi.mocked(coverLettersService.update).mockImplementation(async (_id, content) => {
      order.push("update");
      return { ...LETTER, ...content };
    });
    vi.mocked(coverLettersService.export).mockImplementation(async () => {
      order.push("export");
      return { blob: new Blob(["pdf"]), filename: "Lettre_Motivation_Camille-Moreau_Ingenieur-logiciel_Globex.pdf" };
    });
    renderWizard({ initialLetter: LETTER });

    fireEvent.change(screen.getByLabelText("Corps de la lettre"), { target: { value: "Version finale." } });
    fireEvent.click(screen.getByRole("button", { name: "Continuer vers l’export" }));
    fireEvent.click(await screen.findByRole("button", { name: "Télécharger en PDF" }));

    await waitFor(() => expect(saveBlob).toHaveBeenCalledTimes(1));
    expect(order).toEqual(["update", "export"]);
    expect(coverLettersService.export).toHaveBeenCalledWith(5, "pdf");
    expect(vi.mocked(saveBlob).mock.calls[0][1]).toBe("Lettre_Motivation_Camille-Moreau_Ingenieur-logiciel_Globex.pdf");
  });

  it("exporte en Word, copie la lettre et propose de postuler sur le site de l'offre", async () => {
    vi.mocked(coverLettersService.export).mockResolvedValue({ blob: new Blob(["docx"]), filename: "lettre.docx" });
    renderWizard({ initialLetter: LETTER });
    fireEvent.click(screen.getByRole("button", { name: "Continuer vers l’export" }));

    fireEvent.click(await screen.findByRole("button", { name: "Télécharger en Word (.docx)" }));
    await waitFor(() => expect(coverLettersService.export).toHaveBeenCalledWith(5, "docx"));
    expect(coverLettersService.update).not.toHaveBeenCalled(); // rien a enregistrer : version deja a jour

    fireEvent.click(screen.getByRole("button", { name: "Copier la lettre" }));
    await waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenCalledTimes(1));
    expect(vi.mocked(navigator.clipboard.writeText).mock.calls[0][0]).toContain("Candidature spontanée");

    const apply = screen.getByRole("link", { name: /Postuler sur le site de l’offre/ });
    expect(apply).toHaveAttribute("href", "https://www.tunijobs.com/jobs/1");
  });

  it("affiche une erreur d'export sans bloquer l'interface", async () => {
    vi.mocked(coverLettersService.export).mockRejectedValue(
      new ApiError(503, { message: "L'export de la lettre est momentanément indisponible." })
    );
    renderWizard({ initialLetter: LETTER });
    fireEvent.click(screen.getByRole("button", { name: "Continuer vers l’export" }));

    fireEvent.click(await screen.findByRole("button", { name: "Télécharger en PDF" }));

    expect(await screen.findByText(/momentanément indisponible/)).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("button", { name: "Télécharger en PDF" })).toBeEnabled());
    expect(saveBlob).not.toHaveBeenCalled();
  });
});
