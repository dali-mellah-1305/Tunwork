import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import { ComposePanel } from "./ComposePanel";
import { cvWorkspace } from "@/services/cvWorkspace";
import { cvService } from "@/services/cv";

const state = vi.hoisted(() => ({
  cv: { id: 42, language: "fr", headline: "Profil sauvegardé" },
  flushPending: vi.fn(), reload: vi.fn(), showToast: vi.fn(),
}));
vi.mock("@/hooks/useCvEditor", () => ({ useCvEditor: () => state }));
vi.mock("@/hooks/useToast", () => ({ useToast: () => state }));
vi.mock("@/services/cvWorkspace", () => ({ cvWorkspace: {
  compose: vi.fn(), apply: vi.fn(), importJson: vi.fn(), quota: vi.fn(),
} }));
vi.mock("@/services/cv", async (importOriginal) => ({
  ...await importOriginal<typeof import("@/services/cv")>(),
  cvService: { get: vi.fn() },
}));
vi.mock("@/components/cv-preview/CvPreviewStage", () => ({
  CvPreviewStage: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));
vi.mock("@/components/cv-preview/CvDocument", () => ({
  CvDocument: ({ cv }: { cv: { headline: string } }) => <p>{cv.headline}</p>,
}));

const proposal = { content: { headline: "Proposition IA" }, expected_updated_at: "2026-09-17T12:00:00Z" };
beforeEach(() => {
  vi.clearAllMocks();
  state.flushPending.mockResolvedValue(true);
  state.reload.mockResolvedValue(undefined);
  vi.mocked(cvService.get).mockResolvedValue(state.cv as Awaited<ReturnType<typeof cvService.get>>);
  vi.mocked(cvWorkspace.compose).mockResolvedValue(proposal);
  vi.mocked(cvWorkspace.quota).mockResolvedValue({ limit: 3, remaining: 3, next_available_at: null });
});

function generate() {
  render(<ComposePanel />);
  fireEvent.change(screen.getByLabelText("Votre parcours et le poste recherché"), {
    target: { value: "Développeuse Python depuis 2020." },
  });
  fireEvent.click(screen.getByRole("button", { name: "Générer mon CV" }));
}

describe("Propositions du créateur", () => {
  it("affiche les essais restants calculés par le serveur après une génération", async () => {
    vi.mocked(cvWorkspace.quota)
      .mockResolvedValueOnce({ limit: 3, remaining: 3, next_available_at: null })
      .mockResolvedValue({ limit: 3, remaining: 2, next_available_at: null });
    generate();
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Générations restantes : 2 / 3"));
    expect(cvWorkspace.compose).toHaveBeenCalledOnce();
  });

  it("désactive la génération quand le quota est épuisé au lieu d'envoyer une requête vouée au 429", async () => {
    vi.mocked(cvWorkspace.quota).mockResolvedValue({ limit: 3, remaining: 0, next_available_at: "2026-09-21T08:52:54Z" });
    render(<ComposePanel />);
    fireEvent.change(screen.getByLabelText("Votre parcours et le poste recherché"), {
      target: { value: "Développeuse Python depuis 2020." },
    });
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Générations restantes : 0 / 3"));
    expect(screen.getByRole("status")).toHaveTextContent("Prochain essai disponible le");
    const button = screen.getByRole("button", { name: "Générer mon CV" });
    expect(button).toBeDisabled();
    fireEvent.click(button);
    expect(cvWorkspace.compose).not.toHaveBeenCalled();
  });

  it("ne lance qu'une génération pour deux clics rapprochés", async () => {
    generate();
    fireEvent.click(screen.getByRole("button", { name: "Traitement en cours…" }));
    await screen.findByRole("dialog");
    expect(cvWorkspace.compose).toHaveBeenCalledOnce();
  });

  it("ne modifie le CV qu'après acceptation et recharge le contenu sauvegardé", async () => {
    generate();
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Proposition IA")).toBeInTheDocument();
    expect(cvWorkspace.apply).not.toHaveBeenCalled();
    expect(cvWorkspace.compose).toHaveBeenCalledWith(42, "Développeuse Python depuis 2020.", "professional", "fr", true);
    fireEvent.click(within(dialog).getByRole("button", { name: "Appliquer et sauvegarder" }));
    await waitFor(() => expect(state.reload).toHaveBeenCalledOnce());
    expect(cvWorkspace.apply).toHaveBeenCalledWith(42, proposal);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("permet de refuser la proposition sans écrire", async () => {
    generate();
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Conserver mon CV actuel" }));
    expect(cvWorkspace.apply).not.toHaveBeenCalled();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("interrompt la génération si la sauvegarde préalable échoue", async () => {
    state.flushPending.mockResolvedValue(false);
    generate();
    expect(await screen.findByText("Sauvegardez vos modifications avant de continuer.")).toBeInTheDocument();
    expect(cvWorkspace.compose).not.toHaveBeenCalled();
  });

  it("garde la proposition ouverte en cas de conflit sans annoncer une réussite", async () => {
    vi.mocked(cvWorkspace.apply).mockRejectedValueOnce(new Error("Le CV a changé depuis cet aperçu."));
    generate();
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Appliquer et sauvegarder" }));
    expect(await within(dialog).findByText("Le CV a changé depuis cet aperçu.")).toBeInTheDocument();
    expect(state.reload).not.toHaveBeenCalled();
    expect(state.showToast).not.toHaveBeenCalled();
  });
});
