import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { OAuthButtons } from "./OAuthButtons";
import { apiClient } from "@/services/apiClient";

vi.mock("@/services/apiClient", () => ({ apiClient: { get: vi.fn(), post: vi.fn() } }));
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(apiClient.get).mockResolvedValue({ google: true, github: true });
});

describe("Connexion OAuth", () => {
  it("affiche GitHub uniquement après le choix étudiant", async () => {
    const onProfileChange = vi.fn();
    const { rerender } = render(<OAuthButtons profileType="professional" onProfileChange={onProfileChange} />);
    await waitFor(() => expect(screen.getByRole("button", { name: "Continuer avec Google" })).toBeEnabled());
    expect(screen.queryByRole("button", { name: "Continuer avec GitHub" })).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Type de profil"), { target: { value: "student" } });
    expect(onProfileChange).toHaveBeenCalledWith("student");
    rerender(<OAuthButtons profileType="student" onProfileChange={onProfileChange} />);
    expect(screen.getByRole("button", { name: "Continuer avec GitHub" })).toBeEnabled();
  });
  it("transmet le profil et affiche une erreur compréhensible", async () => {
    vi.mocked(apiClient.post).mockRejectedValue(new Error("La connexion a échoué."));
    render(<OAuthButtons profileType="student" onProfileChange={vi.fn()} next="/dashboard" />);
    const button = screen.getByRole("button", { name: "Continuer avec GitHub" });
    await waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
    expect(await screen.findByText("La connexion a échoué.")).toBeInTheDocument();
    expect(apiClient.post).toHaveBeenCalledWith("/auth/oauth/github/start", { profile_type: "student", next: "/dashboard" });
    expect(button).toBeEnabled();
  });
  it("désactive les fournisseurs non configurés", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ google: false, github: false });
    render(<OAuthButtons profileType="student" onProfileChange={vi.fn()} />);
    expect(await screen.findByText(/ne sont pas encore configurés/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continuer avec Google" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Continuer avec GitHub" })).toBeDisabled();
  });
});
