import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AnalyzePanel } from "./AnalyzePanel";
import { cvImproveService } from "@/services/cvImprove";
import type { AuditIssue, AuditReport } from "@/types/cvImprove";

const state = vi.hoisted(() => ({ cv: { id: 67, country_profile: "FR" }, showToast: vi.fn() }));
vi.mock("@/hooks/useCvEditor", () => ({ useCvEditor: () => state }));
vi.mock("@/hooks/useToast", () => ({ useToast: () => state }));
vi.mock("@/services/cvImprove", () => ({ cvImproveService: { audit: vi.fn(), auditFix: vi.fn() } }));
vi.mock("@/components/cv-editor/shared/ProposalList", () => ({ ProposalList: () => <div>Propositions</div> }));

function issue(id: string, severity: AuditIssue["severity"], fix_mode: AuditIssue["fix_mode"] = "auto"): AuditIssue {
  return { id, severity, fix_mode, title: id, category: "D", category_label: "Champs manquants", detail: "À vérifier", target: null, fix: null };
}

function setup(issues: AuditIssue[]) {
  vi.mocked(cvImproveService.audit).mockResolvedValue({
    score: 71, country: "FR", country_label: "France", issues,
    counts: {
      blocking: issues.filter((i) => i.severity === "blocking").length,
      important: issues.filter((i) => i.severity === "important").length,
      minor: issues.filter((i) => i.severity === "minor").length,
    },
    sub_scores: {} as AuditReport["sub_scores"], spellcheck_available: true, matched_keywords: [], missing_keywords: [],
    has_quantified_results: false, chronology_consistent: true,
  });
  const onEditSection = vi.fn();
  render(<AnalyzePanel onClose={vi.fn()} onOpenDesign={vi.fn()} onImprove={vi.fn()} onEditSection={onEditSection} />);
  return onEditSection;
}

beforeEach(() => { vi.clearAllMocks(); vi.mocked(cvImproveService.auditFix).mockResolvedValue([]); });

describe("Analyse du CV et correction des blocages", () => {
  it("n'envoie que les anomalies bloquantes sélectionnées à la correction", async () => {
    setup([issue("blocage", "blocking"), issue("important", "important"), issue("mineur", "minor")]);
    const button = await screen.findByRole("button", { name: "Corriger 1 anomalie bloquante" });
    expect(screen.getAllByRole("checkbox")).toHaveLength(1);
    expect(screen.queryByLabelText("Offre d'emploi ciblée")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Analyser avec cette offre" })).not.toBeInTheDocument();
    expect(cvImproveService.audit).toHaveBeenCalledWith(67, "FR");
    fireEvent.click(button);
    await waitFor(() => expect(cvImproveService.auditFix).toHaveBeenCalledWith(67, ["blocage"], "FR"));
  });

  it("désactive la correction en l'absence de blocages", async () => {
    setup([issue("mineur", "minor")]);
    const button = await screen.findByRole("button", { name: "Corriger les anomalies bloquantes" });
    expect(button).toBeDisabled();
    fireEvent.click(button);
    expect(cvImproveService.auditFix).not.toHaveBeenCalled();
  });

  it.each([["missing:phone", "personal"], ["date-order:0", "experiences"], ["risk:photo", "personal"]])(
    "ouvre la rubrique à compléter pour %s", async (id, section) => {
      const blocker = issue(id, "blocking", id.startsWith("risk:") ? "redirect" : "none");
      if (blocker.fix_mode === "redirect") blocker.fix = { panel: "profile", field: "photo" };
      const edit = setup([blocker, issue("mineur", "minor")]);
      fireEvent.click(await screen.findByRole("button", { name: "Corriger les anomalies bloquantes" }));
      expect(edit).toHaveBeenCalledWith(section);
      expect(cvImproveService.auditFix).not.toHaveBeenCalled();
    }
  );
});
