import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { CvPreviewStage } from "./CvPreviewStage";

function ThrowsWhen({ shouldThrow }: { shouldThrow: boolean }) {
  if (shouldThrow) throw new Error("boom");
  return <div>Contenu affiché</div>;
}

describe("CvPreviewStage — modes d'ajustement", () => {
  it("« Ajuster » (largeur) est le mode par défaut ; « Page entière » reste disponible", () => {
    render(
      <CvPreviewStage>
        <div>Document</div>
      </CvPreviewStage>
    );

    const fitWidth = screen.getByRole("button", { name: "Ajuster" });
    const fitPage = screen.getByRole("button", { name: "Page entière" });

    expect(fitWidth).toBeDisabled();
    expect(fitWidth).toHaveAttribute("aria-pressed", "true");
    expect(fitPage).not.toBeDisabled();
    expect(fitPage).toHaveAttribute("aria-pressed", "false");
  });

  it("passer en « Page entière » inverse l'état actif des deux boutons", () => {
    render(
      <CvPreviewStage>
        <div>Document</div>
      </CvPreviewStage>
    );

    fireEvent.click(screen.getByRole("button", { name: "Page entière" }));

    expect(screen.getByRole("button", { name: "Page entière" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Page entière" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Ajuster" })).not.toBeDisabled();
    expect(screen.getByRole("button", { name: "Ajuster" })).toHaveAttribute("aria-pressed", "false");
  });

  it("un zoom manuel désactive les deux boutons d'ajustement tant qu'il reste actif", () => {
    render(
      <CvPreviewStage>
        <div>Document</div>
      </CvPreviewStage>
    );

    fireEvent.click(screen.getByRole("button", { name: "Agrandir l'aperçu" }));

    expect(screen.getByRole("button", { name: "Ajuster" })).not.toBeDisabled();
    expect(screen.getByRole("button", { name: "Page entière" })).not.toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Ajuster" }));

    expect(screen.getByRole("button", { name: "Ajuster" })).toBeDisabled();
  });
});

describe("CvPreviewStage — erreur et réessai", () => {
  it("affiche un bouton Réessayer seulement si `onRetry` est fourni, et le déclenche au clic", () => {
    const onRetry = vi.fn();
    render(
      <CvPreviewStage error={<span>Échec du chargement</span>} onRetry={onRetry}>
        <div>Document</div>
      </CvPreviewStage>
    );

    expect(screen.getByText("Échec du chargement")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Réessayer" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("ne propose aucun bouton Réessayer sans `onRetry`", () => {
    render(
      <CvPreviewStage error={<span>Échec du chargement</span>}>
        <div>Document</div>
      </CvPreviewStage>
    );

    expect(screen.queryByRole("button", { name: "Réessayer" })).not.toBeInTheDocument();
  });
});

describe("CvPreviewStage — limite d'erreur de rendu (M25)", () => {
  it("un changement de `documentKey` réinitialise la limite d'erreur au lieu de rester figée", () => {
    // Le render fautif attendu logge volontairement via console.error (React
    // + `componentDidCatch`) : reduit au silence pour ne pas polluer la
    // sortie d'un test qui provoque l'erreur intentionnellement.
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => {});

    const { rerender } = render(
      <CvPreviewStage documentKey="template-a">
        <ThrowsWhen shouldThrow />
      </CvPreviewStage>
    );

    expect(screen.getByText(/n'a pas pu être affiché/)).toBeInTheDocument();

    rerender(
      <CvPreviewStage documentKey="template-b">
        <ThrowsWhen shouldThrow={false} />
      </CvPreviewStage>
    );

    expect(screen.getByText("Contenu affiché")).toBeInTheDocument();
    expect(screen.queryByText(/n'a pas pu être affiché/)).not.toBeInTheDocument();

    consoleError.mockRestore();
  });
});
