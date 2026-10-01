import { fireEvent, render, screen, waitFor, cleanup } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import LoginPage from "./page";
const push = vi.fn();
const login = vi.fn();
const target = "/payment/checkout?plan=12345678-1234-1234-1234-123456789abc";
let params = new URLSearchParams();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }), useSearchParams: () => params }));
vi.mock("@/hooks/useAuth", () => ({ useAuth: () => ({ login }) }));
vi.mock("@/services/apiClient", () => ({ apiClient: { get: vi.fn().mockResolvedValue({ google: false, github: false }) } }));
beforeEach(() => { vi.clearAllMocks(); params = new URLSearchParams({ next: target }); login.mockResolvedValue({ role: "USER" }); });
afterEach(cleanup);
describe("login purchase continuation", () => {
  it("resumes the selected purchase after login", async () => {
    render(<LoginPage />);
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "buyer@example.com" } });
    fireEvent.change(screen.getByLabelText("Mot de passe"), { target: { value: "Password123" } });
    fireEvent.click(screen.getByRole("button", { name: "Se connecter" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith(target));
  });
  it("preserves the selection on the registration link", async () => {
    render(<LoginPage />);
    await screen.findByText(/ne sont pas encore configurés/);
    expect(screen.getByRole("link", { name: "Créer un compte" })).toHaveAttribute("href", "/register?next=" + encodeURIComponent(target));
  });
});
