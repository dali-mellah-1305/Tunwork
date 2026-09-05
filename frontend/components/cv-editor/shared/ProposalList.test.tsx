import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { CheckedProposal } from "@/types/cvVersion";
import { ProposalList } from "./ProposalList";

function makeProposal(overrides: Partial<CheckedProposal> = {}): CheckedProposal {
  return {
    id: "p_1",
    target: "experience:0.description",
    section_label: "Expérience — Développeur @ Sofrecom",
    option_key: "action_verbs",
    before: "Participation au développement de l'API.",
    after: "Conçu et déployé l'API.",
    reason: "Verbe d'action en tête.",
    auto_applicable: false,
    blocked: false,
    blocked_reasons: [],
    ...overrides,
  };
}

function renderList(proposals: CheckedProposal[], overrides: Partial<Parameters<typeof ProposalList>[0]> = {}) {
  const onApply = vi.fn();
  const onCancel = vi.fn();
  render(
    <ProposalList proposals={proposals} onApply={onApply} onCancel={onCancel} {...overrides} />
  );
  return { onApply, onCancel };
}

describe("ProposalList - sélection", () => {
  it("ne pré-coche aucune reformulation issue du modèle", () => {
    renderList([makeProposal()]);

    expect(screen.getByRole("checkbox")).not.toBeChecked();
    expect(screen.getByRole("button", { name: /^Appliquer$/ })).toBeDisabled();
  });

  it("pré-coche les corrections marquées sûres", () => {
    renderList([makeProposal({ auto_applicable: true })]);

    expect(screen.getByRole("checkbox")).toBeChecked();
    expect(screen.getByRole("button", { name: "Appliquer (1)" })).toBeEnabled();
  });

  it("n'applique que les propositions cochées", () => {
    const { onApply } = renderList([
      makeProposal(),
      makeProposal({ id: "p_2", target: "summary", section_label: "Profil professionnel" }),
    ]);

    fireEvent.click(screen.getAllByRole("checkbox")[1]);
    fireEvent.click(screen.getByRole("button", { name: "Appliquer (1)" }));

    expect(onApply).toHaveBeenCalledWith(["p_2"]);
  });

  it("« Tout sélectionner » retient toutes les propositions applicables", () => {
    const { onApply } = renderList([makeProposal(), makeProposal({ id: "p_2" })]);

    fireEvent.click(screen.getByRole("button", { name: "Tout sélectionner" }));
    fireEvent.click(screen.getByRole("button", { name: "Appliquer (2)" }));

    expect(onApply).toHaveBeenCalledWith(["p_1", "p_2"]);
  });
});

describe("ProposalList - propositions bloquées", () => {
  const blocked = makeProposal({
    id: "p_bad",
    after: "Conçu l'API utilisée par 3 équipes.",
    blocked: true,
    blocked_reasons: ["Chiffre(s) absent(s) de votre CV : 3."],
  });

  it("affiche le motif du blocage et rend la case non cochable", () => {
    renderList([blocked]);

    expect(screen.getByText("Chiffre(s) absent(s) de votre CV : 3.")).toBeInTheDocument();
    expect(screen.getByRole("checkbox")).toBeDisabled();
  });

  it("exclut les propositions bloquées du décompte et de « Tout sélectionner »", () => {
    const { onApply } = renderList([makeProposal(), blocked]);

    expect(screen.getByText(/1 amélioration proposée/)).toBeInTheDocument();
    expect(screen.getByText(/1 écartée automatiquement/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Tout sélectionner" }));
    fireEvent.click(screen.getByRole("button", { name: "Appliquer (1)" }));

    expect(onApply).toHaveBeenCalledWith(["p_1"]);
  });
});

describe("ProposalList - cas limites", () => {
  it("annonce l'absence de proposition plutôt qu'une liste vide", () => {
    renderList([]);

    expect(screen.getByText(/Aucune amélioration pertinente trouvée/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Appliquer/ })).not.toBeInTheDocument();
  });

  it("regroupe les propositions par section", () => {
    renderList([
      makeProposal(),
      makeProposal({ id: "p_2" }),
      makeProposal({ id: "p_3", target: "summary", section_label: "Profil professionnel" }),
    ]);

    expect(screen.getByText(/sur 2 sections/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Profil professionnel" })).toBeInTheDocument();
  });

  it("désactive les commandes pendant l'application", () => {
    renderList([makeProposal({ auto_applicable: true })], { isApplying: true });

    expect(screen.getByRole("button", { name: "Ignorer" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Tout sélectionner" })).toBeDisabled();
  });

  it("n'affiche « Régénérer » que si l'action est fournie", () => {
    const { rerender } = render(
      <ProposalList proposals={[makeProposal()]} onApply={vi.fn()} onCancel={vi.fn()} />
    );
    expect(screen.queryByRole("button", { name: "Régénérer" })).not.toBeInTheDocument();

    rerender(
      <ProposalList
        proposals={[makeProposal()]}
        onApply={vi.fn()}
        onCancel={vi.fn()}
        onRegenerate={vi.fn()}
      />
    );
    expect(screen.getByRole("button", { name: "Régénérer" })).toBeInTheDocument();
  });
});
