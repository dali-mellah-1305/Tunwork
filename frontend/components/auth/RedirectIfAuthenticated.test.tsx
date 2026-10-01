import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { RedirectIfAuthenticated } from "./RedirectIfAuthenticated";

const state = vi.hoisted(() => ({
  auth: { isAuthenticated: false, isLoading: false, user: null as { role: string } | null },
  replace: vi.fn(),
}));

vi.mock("@/hooks/useAuth", () => ({ useAuth: () => state.auth }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: state.replace }) }));

function renderHome() {
  render(
    <RedirectIfAuthenticated>
      <p>Page d'accueil publique</p>
    </RedirectIfAuthenticated>
  );
}

beforeEach(() => {
  state.replace.mockClear();
  state.auth = { isAuthenticated: false, isLoading: false, user: null };
});

describe("RedirectIfAuthenticated", () => {
  it("envoie un utilisateur connecte vers son dashboard sans afficher la page publique", () => {
    state.auth = { isAuthenticated: true, isLoading: false, user: { role: "USER" } };
    renderHome();
    expect(state.replace).toHaveBeenCalledWith("/dashboard");
    expect(screen.queryByText("Page d'accueil publique")).not.toBeInTheDocument();
  });

  it("envoie un administrateur connecte vers /admin", () => {
    state.auth = { isAuthenticated: true, isLoading: false, user: { role: "ADMIN" } };
    renderHome();
    expect(state.replace).toHaveBeenCalledWith("/admin");
  });

  it("laisse un visiteur non connecte sur la page publique", () => {
    renderHome();
    expect(screen.getByText("Page d'accueil publique")).toBeInTheDocument();
    expect(state.replace).not.toHaveBeenCalled();
  });

  it("garde la page publique affichee pendant la verification de session, sans rediriger", () => {
    state.auth = { isAuthenticated: false, isLoading: true, user: null };
    renderHome();
    expect(screen.getByText("Page d'accueil publique")).toBeInTheDocument();
    expect(state.replace).not.toHaveBeenCalled();
  });
});
