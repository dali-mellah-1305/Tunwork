import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { ToastProvider } from "@/context/ToastContext";
import { adminService } from "@/services/admin";
import AdminScrapingPage from "./page";

vi.mock("@/services/admin", () => ({
  adminService: {
    listScrapingSources: vi.fn(),
    listScrapingRuns: vi.fn(),
    getScrapingRun: vi.fn(),
    startScraping: vi.fn(),
    listNotifications: vi.fn(),
    markNotificationRead: vi.fn(),
  },
}));

const SOURCES = [
  { slug: "tunijobs", label: "TuniJobs" },
  { slug: "tunisietravail", label: "TunisieTravail" },
  { slug: "keejob", label: "Keejob" },
];

function emptyRunsPage() {
  return { items: [], total: 0, page: 1, page_size: 10 };
}

function emptyNotificationsPage() {
  return { items: [], total: 0, page: 1, page_size: 10, unread_count: 0 };
}

function renderPage() {
  return render(
    <ToastProvider>
      <AdminScrapingPage />
    </ToastProvider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(adminService.listScrapingSources).mockResolvedValue(SOURCES);
  vi.mocked(adminService.listScrapingRuns).mockResolvedValue(emptyRunsPage());
  vi.mocked(adminService.listNotifications).mockResolvedValue(emptyNotificationsPage());
});

describe("AdminScrapingPage", () => {
  it("affiche les sources et un bouton de démarrage actif quand rien ne tourne", async () => {
    renderPage();

    expect(await screen.findByText("TuniJobs")).toBeInTheDocument();
    const button = screen.getByRole("button", { name: /Démarrer le scraping/ });
    expect(button).not.toBeDisabled();
  });

  it("démarre un scraping et affiche le suivi en cours", async () => {
    vi.mocked(adminService.startScraping).mockResolvedValue({
      results: [{ source: "tunijobs", run_id: 42, status: "running", error: null }],
    });
    renderPage();

    const button = await screen.findByRole("button", { name: /Démarrer le scraping/ });
    fireEvent.click(button);

    await waitFor(() => expect(adminService.startScraping).toHaveBeenCalledWith({
      sources: ["tunijobs"],
      period_mode: "today",
    }));
    expect(await screen.findByText("En cours")).toBeInTheDocument();
  });

  it("refuse de démarrer si aucun site n'est sélectionné", async () => {
    renderPage();

    const checkbox = await screen.findByRole("checkbox", { name: "TuniJobs" });
    fireEvent.click(checkbox); // décoche l'unique site présélectionné

    fireEvent.click(screen.getByRole("button", { name: /Démarrer le scraping/ }));

    expect(await screen.findByText(/Sélectionnez au moins un site/)).toBeInTheDocument();
    expect(adminService.startScraping).not.toHaveBeenCalled();
  });

  it("permet de sélectionner plusieurs sites via la checklist", async () => {
    vi.mocked(adminService.startScraping).mockResolvedValue({
      results: [
        { source: "tunijobs", run_id: 1, status: "running", error: null },
        { source: "keejob", run_id: 2, status: "running", error: null },
      ],
    });
    renderPage();

    fireEvent.click(await screen.findByRole("checkbox", { name: "Keejob" }));
    fireEvent.click(screen.getByRole("button", { name: /Démarrer le scraping/ }));

    await waitFor(() => expect(adminService.startScraping).toHaveBeenCalledWith({
      sources: ["tunijobs", "keejob"],
      period_mode: "today",
    }));
  });

  it("refuse une période personnalisée dont la fin précède le début", async () => {
    renderPage();

    fireEvent.click(await screen.findByRole("tab", { name: "Période personnalisée" }));
    fireEvent.change(screen.getByLabelText("Début"), { target: { value: "2026-08-20" } });
    fireEvent.change(screen.getByLabelText("Fin"), { target: { value: "2026-08-01" } });

    fireEvent.click(screen.getByRole("button", { name: /Démarrer le scraping/ }));

    expect(await screen.findByText(/antérieure ou égale/)).toBeInTheDocument();
    expect(adminService.startScraping).not.toHaveBeenCalled();
  });

  it("affiche les notifications non lues et permet de les marquer comme lues", async () => {
    vi.mocked(adminService.listNotifications).mockResolvedValue({
      items: [
        {
          id: 7,
          level: "error",
          title: "Scraping tunijobs echoue",
          message: "Source protegee par un challenge anti-bot (Cloudflare).",
          context: {},
          is_read: false,
          created_at: "2026-08-29T10:00:00Z",
        },
      ],
      total: 1,
      page: 1,
      page_size: 10,
      unread_count: 1,
    });
    vi.mocked(adminService.markNotificationRead).mockResolvedValue(undefined);
    renderPage();

    expect(await screen.findByText("Scraping tunijobs echoue")).toBeInTheDocument();
    expect(screen.getByText(/challenge anti-bot/)).toBeInTheDocument();

    const callsBeforeClick = vi.mocked(adminService.listNotifications).mock.calls.length;
    fireEvent.click(screen.getByRole("button", { name: "Marquer lu" }));

    await waitFor(() => expect(adminService.markNotificationRead).toHaveBeenCalledWith(7));
    // Le rechargement post-marquage vient s'ajouter aux appels de montage
    // (page + historyPage/notificationsPage se declenchent aussi au montage) :
    // on verifie qu'un appel supplementaire a bien eu lieu, sans coupler le
    // test au nombre exact d'appels de montage.
    await waitFor(() =>
      expect(vi.mocked(adminService.listNotifications).mock.calls.length).toBeGreaterThan(callsBeforeClick)
    );
  });

  it("n'affiche aucune notification quand la liste est vide", async () => {
    renderPage();

    expect(await screen.findByText("Aucune notification pour le moment.")).toBeInTheDocument();
  });
});
