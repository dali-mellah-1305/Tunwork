import { describe, expect, it, vi } from "vitest";
import { apiClient } from "@/services/apiClient";
import { cvService } from "@/services/cv";
import type { CvCertification, CvExperience, CvSkill } from "@/types/cv";

vi.mock("@/services/apiClient", () => ({
  apiClient: {
    put: vi.fn().mockResolvedValue([]),
  },
}));

/**
 * Regression : un item tout juste ajoute via "+" (ex. `factories.createEmptyCertification`)
 * reste dans l'etat local (visible dans le formulaire) mais n'a pas encore son
 * champ obligatoire renseigne. L'envoyer tel quel au backend renvoie 422
 * (`min_length=1`) des le premier autosave declenche par la navigation dans
 * l'assistant - avant que l'utilisateur ait eu le temps de le remplir.
 */
describe("cvService - filtrage des items incomplets avant sauvegarde", () => {
  it("replaceCertifications omet les certifications sans nom", async () => {
    const items: CvCertification[] = [
      { client_id: "a", name: "AWS Certified", issuer: null, issue_date: null, issue_date_precision: null, expiry_date: null, expiry_date_precision: null, credential_id: null, url: null },
      { client_id: "b", name: "", issuer: null, issue_date: null, issue_date_precision: null, expiry_date: null, expiry_date_precision: null, credential_id: null, url: null },
      { client_id: "c", name: "   ", issuer: null, issue_date: null, issue_date_precision: null, expiry_date: null, expiry_date_precision: null, credential_id: null, url: null },
    ];

    await cvService.replaceCertifications(1, items);

    const [, body] = vi.mocked(apiClient.put).mock.calls[0];
    expect(body).toEqual([expect.objectContaining({ name: "AWS Certified" })]);
  });

  it("replaceExperiences omet un item tant que l'un des deux champs obligatoires manque", async () => {
    const items: CvExperience[] = [
      {
        client_id: "a", job_title: "Développeuse", company: "ACME", city: null, country: null, contract_type: null,
        start_date: null, start_date_precision: null, end_date: null, end_date_precision: null, is_current: false,
        description: null, missions: [], achievements: [], technologies: [],
      },
      {
        // Intitule renseigne mais entreprise pas encore saisie : le backend
        // exige les deux (`min_length=1` sur `company`), donc toujours exclu.
        client_id: "b", job_title: "Développeuse", company: "", city: null, country: null, contract_type: null,
        start_date: null, start_date_precision: null, end_date: null, end_date_precision: null, is_current: false,
        description: null, missions: [], achievements: [], technologies: [],
      },
    ];

    await cvService.replaceExperiences(2, items);

    const [, body] = vi.mocked(apiClient.put).mock.calls.at(-1)!;
    expect(body).toEqual([expect.objectContaining({ job_title: "Développeuse", company: "ACME" })]);
  });

  it("replaceSkills omet les competences sans nom", async () => {
    const items: CvSkill[] = [
      { client_id: "a", name: "Python", category: "technique", level: null, years_experience: null },
      { client_id: "b", name: "", category: "technique", level: null, years_experience: null },
    ];

    await cvService.replaceSkills(3, items);

    const [, body] = vi.mocked(apiClient.put).mock.calls.at(-1)!;
    expect(body).toEqual([expect.objectContaining({ name: "Python" })]);
  });
});
