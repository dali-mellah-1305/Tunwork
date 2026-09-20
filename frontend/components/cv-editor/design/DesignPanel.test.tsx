import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { DesignPanel } from "./DesignPanel";

const calls = vi.hoisted(() => ({ updateCore: vi.fn(), applyStyle: vi.fn(), catalog: vi.fn() }));
vi.mock("@/hooks/useToast", () => ({ useToast: () => ({ showToast: vi.fn() }) }));
vi.mock("@/services/cvImprove", () => ({ cvImproveService: { styleCatalog: calls.catalog } }));
vi.mock("@/hooks/useCvEditor", async () => {
  const { useState } = await import("react");
  return { useCvEditor: () => {
    const [cv, setCv] = useState({ id: 1, design_settings: {}, sections_order: ["summary", "experiences", "skills"] });
    return { cv, applyStyle: calls.applyStyle, updateCore: (patch: { sections_order: string[] }) => {
      calls.updateCore(patch);
      setCv(current => ({ ...current, ...patch }));
    } };
  } };
});

it("cumule deux déplacements immédiats sans attendre la sauvegarde ni recharger le catalogue", async () => {
  calls.catalog.mockResolvedValue({ palettes: [], font_pairs: [], layouts: [], density_controls: [],
    visual_toggles: [], section_order_presets: [],
    section_labels: { summary: "Profil", experiences: "Expériences", skills: "Compétences" } });
  render(<DesignPanel onClose={vi.fn()} />);
  fireEvent.click(await screen.findByRole("button", { name: "Monter Compétences" }));
  fireEvent.click(screen.getByRole("button", { name: "Monter Compétences" }));
  expect(calls.updateCore).toHaveBeenNthCalledWith(1, { sections_order: ["summary", "skills", "experiences"] });
  expect(calls.updateCore).toHaveBeenNthCalledWith(2, { sections_order: ["skills", "summary", "experiences"] });
  expect(within(screen.getByRole("list")).getAllByRole("listitem")[0]).toHaveTextContent("Compétences");
  expect(screen.getByRole("button", { name: "Monter Compétences" })).toBeDisabled();
  expect(calls.catalog).toHaveBeenCalledTimes(1);
  expect(calls.applyStyle).not.toHaveBeenCalled();
});
