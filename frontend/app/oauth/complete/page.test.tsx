import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import CompleteOAuthPage from "./page";
import { apiClient } from "@/services/apiClient";

vi.mock("@/services/apiClient", () => ({ apiClient: { get: vi.fn(), post: vi.fn() } }));
const profile = { provider: "github", full_name: "Camille", email: null, profile_type: "student", needs_link: false };
beforeEach(() => { vi.clearAllMocks(); });

describe("Finalisation OAuth", () => {
  it("demande une preuve email avant de proposer la création", async () => {
    vi.mocked(apiClient.get).mockResolvedValue(profile);
    vi.mocked(apiClient.post).mockResolvedValue({ message: "Code envoyé." });
    render(<CompleteOAuthPage />);
    await screen.findByLabelText("Adresse email");
    expect(screen.queryByRole("button", { name: "Créer mon compte" })).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Adresse email"), { target: { value: "camille@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Envoyer le code" }));
    await screen.findByText("Code envoyé.");
    expect(apiClient.post).toHaveBeenCalledWith("/auth/oauth/email/request", { email: "camille@example.com" });
    vi.mocked(apiClient.get).mockResolvedValue({ ...profile, email: "camille@example.com" });
    fireEvent.change(screen.getByLabelText("Code reçu par email"), { target: { value: "123456" } });
    fireEvent.click(screen.getByRole("button", { name: "Confirmer mon email" }));
    const create = await screen.findByRole("button", { name: "Créer mon compte" });
    expect(create).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox"));
    expect(create).toBeEnabled();
  });
  it("demande le rattachement explicite d'un compte existant", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ ...profile, email: "camille@example.com", needs_link: true });
    vi.mocked(apiClient.post).mockRejectedValue(new Error("Confirmez votre mot de passe."));
    render(<CompleteOAuthPage />);
    fireEvent.change(await screen.findByLabelText("Mot de passe TunWork"), { target: { value: "incorrect" } });
    fireEvent.click(screen.getByRole("button", { name: "Rattacher et me connecter" }));
    await waitFor(() => expect(apiClient.post).toHaveBeenCalledWith("/auth/oauth/complete", {
      full_name: "Camille", accept_terms: false, password: "incorrect",
    }));
    expect(await screen.findByText("Confirmez votre mot de passe.")).toBeInTheDocument();
  });
});
