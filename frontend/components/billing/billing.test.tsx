import { fireEvent, render, screen, waitFor, cleanup } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { billingService } from "@/services/billing";
import { CurrentPlan } from "./CurrentPlan";
import { Checkout } from "./Checkout";
import { PaymentResult } from "./PaymentResult";
import { PricingSection } from "@/components/home/PricingSection";
import type { Payment, Plan } from "@/types/billing";

const push = vi.fn();
let authenticated = false;
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/hooks/useAuth", () => ({ useAuth: () => ({ isAuthenticated: authenticated, isLoading: false }) }));
vi.mock("@/services/billing", () => ({ billingService: { plans: vi.fn(), quote: vi.fn(), checkout: vi.fn(), subscription: vi.fn(), verify: vi.fn() } }));
const id = "12345678-1234-1234-1234-123456789abc";
const plan: Plan = { id, name: "Pro", slug: "pro", description: "Pack professionnel", price_millimes: 30000, currency: "TND", duration_days: 30, features: [], active: true, display_order: 1, badge: "", discount_percent: 0 };
const quote = { amount_millimes: 30000, discount_millimes: 0, final_millimes: 30000, currency: "TND" as const };
beforeEach(() => {
  vi.clearAllMocks(); sessionStorage.clear(); authenticated = false;
  vi.mocked(billingService.plans).mockResolvedValue([plan]);
  vi.mocked(billingService.quote).mockResolvedValue(quote);
});
afterEach(cleanup);
describe("billing UI", () => {
  it("shows Free and upgrade without inferring premium", async () => {
    vi.mocked(billingService.subscription).mockResolvedValue({ name: "Free", slug: "free", status: "active", ends_at: null });
    render(<CurrentPlan />);
    expect(await screen.findByText("Free")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Passer à Pro" })).toHaveAttribute("href", "/#tarifs");
  });
  it.each(["Pro", "Business", "Business Plus"])("shows the server plan %s", async name => {
    vi.mocked(billingService.subscription).mockResolvedValue({ name, slug: name.toLowerCase(), status: "active", ends_at: "2030-01-01T00:00:00Z" });
    render(<CurrentPlan />);
    expect(await screen.findByText(name)).toBeInTheDocument();
    expect(screen.getByText(/Actif jusqu/)).toBeInTheDocument();
  });
  it("does not label a failed subscription request Free", async () => {
    vi.mocked(billingService.subscription).mockRejectedValue(new Error("offline"));
    render(<CurrentPlan />);
    expect(await screen.findByText(/indisponible/)).toBeInTheDocument();
    expect(screen.queryByText("Free")).not.toBeInTheDocument();
  });
  it("anonymous pricing links to login and retains the pack", async () => {
    render(<PricingSection />);
    const link = (await screen.findByRole("button", { name: "Choisir Pro" })).closest("a");
    expect(link).toHaveAttribute("href", "/login?next=" + encodeURIComponent("/payment/checkout?plan=" + id));
  });
  it("authenticated pricing links to checkout", async () => {
    authenticated = true; render(<PricingSection />);
    expect((await screen.findByRole("button", { name: "Choisir Pro" })).closest("a")).toHaveAttribute("href", "/payment/checkout?plan=" + id);
  });
  it("checkout sends plan, code and stable key without a client amount", async () => {
    vi.mocked(billingService.checkout).mockResolvedValue({ id: "transaction-id", status: "REVIEW" } as Payment);
    render(<Checkout planId={id} />);
    const button = await screen.findByRole("button", { name: "Payer avec Flouci" });
    fireEvent.click(button);
    await waitFor(() => expect(billingService.checkout).toHaveBeenCalledWith(id, "", expect.any(String)));
    expect(push).toHaveBeenCalledWith("/payment/return?transaction=transaction-id");
  });
  it("editing a promo requires a new server quote", async () => {
    render(<Checkout planId={id} />);
    await screen.findByRole("button", { name: "Payer avec Flouci" });
    fireEvent.change(screen.getByLabelText(/Code promotionnel/), { target: { value: "WELCOME20" } });
    expect(screen.getByRole("button", { name: "Payer avec Flouci" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Recalculer le prix" }));
    await waitFor(() => expect(billingService.quote).toHaveBeenLastCalledWith(id, "WELCOME20"));
  });
  it("return stays pending until the server confirms payment", async () => {
    vi.mocked(billingService.verify).mockResolvedValue({ id, plan, user_id: 1, plan_id: id, created_at: "2026-09-12T12:00:00Z", status: "PENDING", ...quote });
    render(<PaymentResult id={id} />);
    expect(await screen.findByRole("heading", { name: "En attente" })).toBeInTheDocument();
    expect(screen.queryByText(/Votre abonnement est actif/)).not.toBeInTheDocument();
    expect(billingService.verify).toHaveBeenCalledWith(id);
  });
});
