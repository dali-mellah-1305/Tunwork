import { describe, expect, it } from "vitest";
import { WIZARD_STEPS, wizardStepIndex } from "./wizardSteps";
import { DEFAULT_DESIGN_SETTINGS, DEFAULT_TEMPLATE_ID, type Cv } from "@/types/cv";

function makeCv(overrides: Partial<Cv> = {}): Cv {
  return {
    id: 1,
    name: "Mon CV",
    status: "draft",
    language: "fr",
    other_links: [],
    visible_optional_fields: [],
    design_settings: DEFAULT_DESIGN_SETTINGS,
    template_id: DEFAULT_TEMPLATE_ID,
    sections_order: [],
    hidden_sections: [],
    experiences: [],
    education_entries: [],
    skills: [],
    languages: [],
    certifications: [],
    projects: [],
    custom_sections: [],
    completeness_score: 0,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    ...overrides,
  };
}

describe("WIZARD_STEPS order", () => {
  it("place 'personal' en premier et 'review' en dernier", () => {
    expect(WIZARD_STEPS[0].id).toBe("personal");
    expect(WIZARD_STEPS[WIZARD_STEPS.length - 1].id).toBe("review");
    expect(wizardStepIndex("personal")).toBe(0);
  });

  it("place l'etape 'template' immediatement avant 'review'", () => {
    expect(WIZARD_STEPS[WIZARD_STEPS.length - 2].id).toBe("template");
    expect(wizardStepIndex("template")).toBe(WIZARD_STEPS.length - 2);
  });
});

describe("WIZARD_STEPS isComplete", () => {
  it("personal: complet seulement avec prenom + nom + email", () => {
    const step = WIZARD_STEPS.find((s) => s.id === "personal")!;
    expect(step.isComplete(makeCv())).toBe(false);
    expect(step.isComplete(makeCv({ first_name: "Camille" }))).toBe(false);
    expect(step.isComplete(makeCv({ first_name: "Camille", last_name: "Moreau" }))).toBe(false);
    expect(
      step.isComplete(makeCv({ first_name: "Camille", last_name: "Moreau", email: "camille@example.com" }))
    ).toBe(true);
  });

  it("summary: exige au moins 40 caracteres, coherent avec le seuil backend de completeness", () => {
    const step = WIZARD_STEPS.find((s) => s.id === "summary")!;
    expect(step.isComplete(makeCv({ professional_summary: "Trop court" }))).toBe(false);
    expect(
      step.isComplete(makeCv({ professional_summary: "Développeuse Full Stack avec 5 ans d'expérience en France." }))
    ).toBe(true);
  });

  it("skills: exige au moins 3 competences (aligne sur le calcul de completeness backend)", () => {
    const step = WIZARD_STEPS.find((s) => s.id === "skills")!;
    const skill = (name: string) => ({ client_id: name, name, category: "technique" as const });
    expect(step.isComplete(makeCv({ skills: [skill("Python"), skill("SQL")] }))).toBe(false);
    expect(step.isComplete(makeCv({ skills: [skill("Python"), skill("SQL"), skill("Docker")] }))).toBe(true);
  });

  it("les sections optionnelles (certifications/projets/autres) restent completes des qu'un element existe", () => {
    const certifications = WIZARD_STEPS.find((s) => s.id === "certifications")!;
    expect(certifications.isComplete(makeCv())).toBe(false);
    expect(
      certifications.isComplete(
        makeCv({ certifications: [{ client_id: "c1", name: "AWS Certified" }] })
      )
    ).toBe(true);
  });

  it("template: complet des qu'un template_id est present (toujours vrai, un defaut existe)", () => {
    const step = WIZARD_STEPS.find((s) => s.id === "template")!;
    expect(step.isComplete(makeCv())).toBe(true);
  });

  it("review est toujours consideree complete", () => {
    const review = WIZARD_STEPS.find((s) => s.id === "review")!;
    expect(review.isComplete(makeCv())).toBe(true);
  });
});
