import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { ToastProvider } from "@/context/ToastContext";
import { cvService } from "@/services/cv";
import { ApiError } from "@/types";
import { DashboardSidebar } from "./DashboardSidebar";

const push = vi.fn();
let currentPathname = "/dashboard";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
  usePathname: () => currentPathname,
}));

vi.mock("@/services/cv", () => ({
  cvService: { create: vi.fn() },
}));

// Subscription rendering has dedicated billing tests; keep these navigation
// tests independent of network requests and asynchronous badge updates.
vi.mock("@/components/billing/CurrentPlan", () => ({ CurrentPlan: () => null }));

function renderSidebar() {
  return render(
    <ToastProvider>
      <DashboardSidebar />
    </ToastProvider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  currentPathname = "/dashboard";
});

describe("DashboardSidebar - navigation", () => {
  it("marque « Mes CV » actif sur /dashboard et « Offres recommandées » actif sur /dashboard/jobs", () => {
    currentPathname = "/dashboard/jobs";
    renderSidebar();

    const links = screen.getAllByRole("link");
    const jobsLink = links.find((link) => link.getAttribute("href") === "/dashboard/jobs");
    const cvLink = links.find((link) => link.getAttribute("href") === "/dashboard" && link.textContent?.includes("Mes CV"));

    expect(jobsLink).toHaveAttribute("aria-current", "page");
    expect(cvLink).not.toHaveAttribute("aria-current");
  });

  it("propose « Lettres de motivation » et le marque actif sur /dashboard/letters/new", () => {
    currentPathname = "/dashboard/letters/new";
    renderSidebar();

    const lettersLink = screen.getAllByRole("link").find((link) => link.getAttribute("href") === "/dashboard/letters");

    expect(lettersLink).toHaveTextContent("Lettres de motivation");
    expect(lettersLink).toHaveAttribute("aria-current", "page");
  });

  it("le lien « Importer mon ancien CV » pointe vers /cv/import", () => {
    renderSidebar();
    const importLinks = screen.getAllByRole("link", { name: /Importer mon ancien CV/ });
    expect(importLinks[0]).toHaveAttribute("href", "/cv/import");
  });
});

describe("DashboardSidebar - creation de CV", () => {
  it("« Créer un nouveau CV » cree le CV puis navigue vers son editeur", async () => {
    vi.mocked(cvService.create).mockResolvedValue({ id: 77 } as never);
    renderSidebar();

    fireEvent.click(screen.getAllByRole("button", { name: /Créer un nouveau CV/ })[0]);

    await waitFor(() => expect(cvService.create).toHaveBeenCalledTimes(1));
    expect(push).toHaveBeenCalledWith("/dashboard/77");
  });

  it("affiche une erreur et ne navigue pas si la creation echoue", async () => {
    vi.mocked(cvService.create).mockRejectedValue(new ApiError(500, { message: "Erreur serveur." }));
    renderSidebar();

    fireEvent.click(screen.getAllByRole("button", { name: /Créer un nouveau CV/ })[0]);

    await screen.findByText("Erreur serveur.");
    expect(push).not.toHaveBeenCalled();
  });
});
