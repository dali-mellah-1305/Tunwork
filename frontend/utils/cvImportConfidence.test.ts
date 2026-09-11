import { beforeEach, describe, expect, it } from "vitest";
import type { CvImportDraft } from "@/types/cvImport";
import { buildExperiencesFromDraft } from "@/utils/cvImportMapping";
import {
  buildImportFieldWarnings,
  clearImportFieldWarnings,
  readImportFieldWarnings,
  storeImportFieldWarnings,
} from "@/utils/cvImportConfidence";

function draft(overrides: Partial<CvImportDraft> = {}): CvImportDraft {
  return {
    personal_info: {},
    professional_summary: null,
    experiences: [],
    education: [],
    skills: [],
    languages: [],
    certifications: [],
    projects: [],
    raw_text: "",
    ai_structured: true,
    warnings: [],
    ...overrides,
  };
}

function evidence(interpretation_confidence: number) {
  return { source_text: "texte source", interpretation_confidence };
}

describe("cvImportConfidence", () => {
  it("signale un champ personnel sous le seuil de confiance et ignore un champ fiable", () => {
    const source = draft({
      personal_info: { email: "camille@example.com", city: "Lyon" },
      field_evidence: {
        "$.personal_info.email": evidence(0.55),
        "$.personal_info.city": evidence(0.95),
      },
    });

    const warnings = buildImportFieldWarnings(source, {
      experiences: [],
      education: [],
      projects: [],
      certifications: [],
      languages: [],
    });

    expect(warnings.personal).toEqual(["email"]);
  });

  it("signale professional_summary via summaryFields quand sa preuve est peu fiable", () => {
    const source = draft({
      professional_summary: "Résumé approximatif.",
      field_evidence: { "$.professional_summary": evidence(0.4) },
    });

    const warnings = buildImportFieldWarnings(source, {
      experiences: [],
      education: [],
      projects: [],
      certifications: [],
      languages: [],
    });

    expect(warnings.summaryFields).toEqual(["professional_summary"]);
  });

  it("realigne l'indice du brouillon sur le bon client_id apres qu'une entree incomplete a ete retiree", () => {
    // La 1ere experience du brouillon est incomplete (retiree par buildExperiencesFromDraft) :
    // la preuve peu fiable a l'indice [1] doit donc pointer vers la 1ere entree du tableau FINAL, pas la 2e.
    const source = draft({
      experiences: [
        { job_title: "", company: "Incomplète", is_current: false },
        { job_title: "Développeuse", company: "Tunisie Telecom", is_current: true },
      ],
      field_evidence: { "$.experiences[1].company": evidence(0.5) },
    });

    const experiences = buildExperiencesFromDraft(source);
    expect(experiences).toHaveLength(1);

    const warnings = buildImportFieldWarnings(source, {
      experiences,
      education: [],
      projects: [],
      certifications: [],
      languages: [],
    });

    expect(warnings.experiences).toEqual([experiences[0].client_id]);
  });

  it("ne signale rien quand toutes les preuves sont fiables ou absentes", () => {
    const source = draft({
      personal_info: { email: "camille@example.com" },
      field_evidence: { "$.personal_info.email": evidence(0.92) },
    });

    const warnings = buildImportFieldWarnings(source, {
      experiences: [],
      education: [],
      projects: [],
      certifications: [],
      languages: [],
    });

    expect(warnings).toEqual({
      personal: [],
      summaryFields: [],
      experiences: [],
      education: [],
      projects: [],
      certifications: [],
      languages: [],
    });
  });

  describe("persistance ephemere (sessionStorage)", () => {
    beforeEach(() => {
      sessionStorage.clear();
    });

    it("stocke, relit puis efface les avertissements d'un CV importe", () => {
      const warnings = {
        personal: ["email"],
        summaryFields: [],
        experiences: [],
        education: [],
        projects: [],
        certifications: [],
        languages: [],
      };

      storeImportFieldWarnings(42, warnings);
      expect(readImportFieldWarnings(42)).toEqual(warnings);

      clearImportFieldWarnings(42);
      expect(readImportFieldWarnings(42)).toBeNull();
    });

    it("n'ecrit rien quand il n'y a aucun avertissement", () => {
      storeImportFieldWarnings(7, {
        personal: [],
        summaryFields: [],
        experiences: [],
        education: [],
        projects: [],
        certifications: [],
        languages: [],
      });

      expect(readImportFieldWarnings(7)).toBeNull();
    });
  });
});
