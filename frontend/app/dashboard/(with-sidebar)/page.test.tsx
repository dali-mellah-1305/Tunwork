import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { ToastProvider } from "@/context/ToastContext";
import { cvService } from "@/services/cv";
import { ApiError } from "@/types";
import type { CvListItem } from "@/types/cv";
import DashboardPage from "./page";

// Reproduit le bug observe en conditions reelles : la suppression/duplication
// d'un CV depuis le tableau de bord partait deux ou trois fois pour un seul
// clic (la seule protection etait `disabled={isLoading}`, qui depend d'un
// re-rendu React et ne bloque pas des clics tres rapproches). Le premier
// DELETE reussissait (204), les suivants tombaient sur un CV deja supprime
// (404 "CV introuvable"), affichant une erreur trompeuse alors que la
// suppression avait fonctionne. Verrouille ici via un `useRef` synchrone
// dans `handleDuplicate`/`handleDeleteConfirm` (app/dashboard/page.tsx).

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

vi.mock("@/services/cv", () => ({
  cvService: {
    list: vi.fn(),
    remove: vi.fn(),
    duplicate: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
  },
}));

const sampleCv: CvListItem = {
  id: 42,
  name: "Mon CV",
  status: "draft",
  completeness_score: 30,
  updated_at: new Date().toISOString(),
};

function renderDashboard() {
  return render(
    <ToastProvider>
      <DashboardPage />
    </ToastProvider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(cvService.list).mockResolvedValue([sampleCv]);
  vi.mocked(cvService.remove).mockResolvedValue(undefined);
  vi.mocked(cvService.duplicate).mockResolvedValue({} as never);
});

describe("DashboardPage - protection contre les doubles soumissions", () => {
  it("n'envoie qu'une seule requete DELETE malgre plusieurs clics rapproches sur Supprimer", async () => {
    renderDashboard();

    fireEvent.click(await screen.findByLabelText(`Actions pour ${sampleCv.name}`));
    fireEvent.click(await screen.findByRole("menuitem", { name: "Supprimer" }));

    const confirmButton = await screen.findByRole("button", { name: "Supprimer définitivement" });
    // Simule 3 clics tres rapproches, avant que React n'ait pu re-rendre le
    // bouton en `disabled` entre chacun (c'est exactement ce que la seule
    // protection `disabled={isLoading}` ne peut pas garantir).
    fireEvent.click(confirmButton);
    fireEvent.click(confirmButton);
    fireEvent.click(confirmButton);

    await waitFor(() => expect(cvService.remove).toHaveBeenCalled());
    expect(cvService.remove).toHaveBeenCalledTimes(1);
    expect(cvService.remove).toHaveBeenCalledWith(sampleCv.id);
  });

  it("ignore un second Dupliquer declenche pendant que le premier est encore en vol", async () => {
    // Le menu se referme a chaque clic : la vulnerabilite reelle n'est pas un
    // double-clic sur le meme item, mais un utilisateur impatient qui rouvre
    // le menu et reclique "Dupliquer" avant que la premiere requete ait
    // repondu - chemin qui n'avait absolument aucune protection (contrairement
    // a la suppression, qui a au moins `disabled={isLoading}`).
    let resolveFirstCall: (() => void) | undefined;
    vi.mocked(cvService.duplicate).mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveFirstCall = () => resolve({} as never);
        })
    );

    renderDashboard();

    fireEvent.click(await screen.findByLabelText(`Actions pour ${sampleCv.name}`));
    fireEvent.click(await screen.findByRole("menuitem", { name: "Dupliquer" }));

    await waitFor(() => expect(cvService.duplicate).toHaveBeenCalledTimes(1));

    // Reouvre le menu et reclique "Dupliquer" AVANT que la 1ere requete ne resolve.
    fireEvent.click(await screen.findByLabelText(`Actions pour ${sampleCv.name}`));
    fireEvent.click(await screen.findByRole("menuitem", { name: "Dupliquer" }));

    resolveFirstCall?.();
    await screen.findByText("« Mon CV » a été dupliqué.");

    expect(cvService.duplicate).toHaveBeenCalledTimes(1);
    expect(cvService.duplicate).toHaveBeenCalledWith(sampleCv.id);
  });
});

describe("DashboardPage - suppression d'un CV deja supprime", () => {
  it("traite un 404 sur DELETE comme un succes silencieux, pas une erreur", async () => {
    // Meme si le verrou synchrone echoue a empecher une requete redondante
    // (bundle client obsolete, requete rejouee...), un 404 sur une suppression
    // signifie que l'objectif de l'utilisateur (le CV n'existe plus) est deja
    // atteint : ca ne doit jamais s'afficher comme une erreur alarmante.
    vi.mocked(cvService.remove).mockRejectedValue(new ApiError(404, { message: "CV introuvable." }));

    renderDashboard();

    fireEvent.click(await screen.findByLabelText(`Actions pour ${sampleCv.name}`));
    fireEvent.click(await screen.findByRole("menuitem", { name: "Supprimer" }));
    fireEvent.click(await screen.findByRole("button", { name: "Supprimer définitivement" }));

    await waitFor(() => expect(cvService.remove).toHaveBeenCalledTimes(1));
    // La modale se ferme (comme un succes) et aucun toast d'erreur n'apparait.
    await waitFor(() => expect(screen.queryByText("Supprimer le CV")).not.toBeInTheDocument());
    expect(screen.queryByText("CV introuvable.")).not.toBeInTheDocument();
    expect(screen.queryByText(/erreur/i)).not.toBeInTheDocument();
  });
});
