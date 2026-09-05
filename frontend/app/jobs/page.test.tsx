import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { jobOffersService } from "@/services/jobOffers";
import JobsPage from "./page";

vi.mock("@/services/jobOffers", () => ({
  jobOffersService: {
    list: vi.fn(),
    listCategories: vi.fn(),
  },
}));

const JOBS = [
  {
    id: 1,
    title: "Développeur Python",
    company_name: "ACME",
    category: "Informatique",
    location: "Tunis",
    contract_type: "CDI",
    publication_date: "2026-08-20",
    source: "tunijobs",
    status: "ACTIVE" as const,
  },
];

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(jobOffersService.listCategories).mockResolvedValue(["Informatique", "Finance"]);
  vi.mocked(jobOffersService.list).mockResolvedValue({ items: JOBS, total: 1, page: 1, page_size: 12 });
});

describe("JobsPage", () => {
  it("affiche les offres actives renvoyées par l'API", async () => {
    render(<JobsPage />);

    expect(await screen.findByText("Développeur Python")).toBeInTheDocument();
    expect(screen.getByText("ACME")).toBeInTheDocument();
  });

  it("affiche un etat vide explicite quand aucune offre ne correspond", async () => {
    vi.mocked(jobOffersService.list).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 12 });
    render(<JobsPage />);

    expect(await screen.findByText(/Aucune offre disponible/)).toBeInTheDocument();
  });

  it("relance la recherche quand la catégorie change", async () => {
    render(<JobsPage />);
    await screen.findByText("Développeur Python");

    fireEvent.change(screen.getByLabelText("Filtrer par catégorie"), { target: { value: "Finance" } });

    await waitFor(() =>
      expect(jobOffersService.list).toHaveBeenLastCalledWith(
        1,
        12,
        expect.objectContaining({ category: "Finance" })
      )
    );
  });
});
