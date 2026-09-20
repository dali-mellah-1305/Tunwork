import { render, screen, within } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import AdminAiUsagePage from "./page";
import { adminService } from "@/services/admin";
import type { AiUsageCandidateRow } from "@/types/admin";

vi.mock("@/services/admin", () => ({ adminService: {
  getAiUsageSummary: vi.fn(), getAiUsageByCandidate: vi.fn(), getAiUsageByModel: vi.fn(),
} }));

beforeEach(() => {
  vi.clearAllMocks();
  const totals = { total_tokens: 100, input_tokens: 70, output_tokens: 30, calls: 1 };
  vi.mocked(adminService.getAiUsageSummary).mockResolvedValue({ today: totals, month: totals });
  vi.mocked(adminService.getAiUsageByModel).mockResolvedValue({ items: [] });
});

it.each([undefined, null, NaN])("affiche une valeur indisponible sans planter si la semaine vaut %s", async (week) => {
  const row = { user_id: 1, full_name: "Camille", email: "camille@example.com", today_tokens: 0,
    month_tokens: 300, ...(week === undefined ? {} : { week_tokens: week }) };
  vi.mocked(adminService.getAiUsageByCandidate).mockResolvedValue({
    items: [row as AiUsageCandidateRow], total: 1, page: 1, page_size: 20,
  });
  render(<AdminAiUsagePage />);
  const candidate = (await screen.findByText("Camille")).closest("tr")!;
  expect(within(candidate).getByText("Indisponible")).toBeInTheDocument();
  expect(within(candidate).getByText("0")).toBeInTheDocument();
  expect(within(candidate).getByText("300")).toBeInTheDocument();
});

it("affiche le total hebdomadaire transmis par le serveur", async () => {
  vi.mocked(adminService.getAiUsageByCandidate).mockResolvedValue({ items: [{
    user_id: 1, full_name: "Camille", email: "camille@example.com", today_tokens: 10,
    week_tokens: 12345, month_tokens: 20000,
  }], total: 1, page: 1, page_size: 20 });
  render(<AdminAiUsagePage />);
  const candidate = (await screen.findByText("Camille")).closest("tr")!;
  expect(within(candidate).getAllByRole("cell")[3].textContent).toBe((12345).toLocaleString("fr-FR"));
  expect(within(candidate).queryByText("Indisponible")).not.toBeInTheDocument();
});

it("affiche les modèles Cavi et leur configuration avec les tokens réels", async () => {
  vi.mocked(adminService.getAiUsageByCandidate).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
  vi.mocked(adminService.getAiUsageByModel).mockResolvedValue({ items: [
    { provider: "gemini", model: "gemini-3.6-flash", today_tokens: 120, month_tokens: 200, is_cavi_model: true, is_configured: true },
    { provider: "gemini", model: "gemini-3.5-flash", today_tokens: 0, month_tokens: 0, is_cavi_model: true, is_configured: false },
  ] });
  render(<AdminAiUsagePage />);
  const active = (await screen.findByText("gemini-3.6-flash · Cavi")).closest("tr")!;
  expect(within(active).getByText("Configuré")).toBeInTheDocument();
  expect(within(active).getByText("200")).toBeInTheDocument();
  const reference = screen.getByText("gemini-3.5-flash · Cavi").closest("tr")!;
  expect(within(reference).getByText("Référence Cavi (non configuré)")).toBeInTheDocument();
});
