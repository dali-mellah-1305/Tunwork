import { describe, expect, it } from "vitest";
import { getPersonalStepErrors, hasPersonalStepErrors } from "./cvStepValidation";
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

describe("getPersonalStepErrors", () => {
  it("signale les trois champs comme requis sur un CV vide", () => {
    const errors = getPersonalStepErrors(makeCv());
    expect(errors.first_name).toBe("Ce champ est requis.");
    expect(errors.last_name).toBe("Ce champ est requis.");
    expect(errors.email).toBe("Ce champ est requis.");
  });

  it("ne signale pas un champ requis rempli seulement d'espaces comme valide", () => {
    const errors = getPersonalStepErrors(makeCv({ first_name: "   " }));
    expect(errors.first_name).toBe("Ce champ est requis.");
  });

  it("distingue email manquant (requis) de email mal forme (invalide)", () => {
    expect(getPersonalStepErrors(makeCv({ first_name: "C", last_name: "M" })).email).toBe("Ce champ est requis.");
    expect(
      getPersonalStepErrors(makeCv({ first_name: "C", last_name: "M", email: "pas-un-email" })).email
    ).toBe("Adresse email invalide.");
  });

  it("ne renvoie aucune erreur quand les trois champs sont valides", () => {
    const cv = makeCv({ first_name: "Camille", last_name: "Moreau", email: "camille@example.com" });
    expect(getPersonalStepErrors(cv)).toEqual({});
    expect(hasPersonalStepErrors(cv)).toBe(false);
  });

  it("le telephone et la localisation, non requis par le produit, ne bloquent jamais", () => {
    const cv = makeCv({ first_name: "Camille", last_name: "Moreau", email: "camille@example.com", phone: null, city: null });
    expect(hasPersonalStepErrors(cv)).toBe(false);
  });
});
