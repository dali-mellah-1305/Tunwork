import { beforeEach, describe, expect, it, vi } from "vitest";
import { apiClient } from "@/services/apiClient";
import { cvTemplatesService } from "@/services/cvTemplates";

vi.mock("@/services/apiClient", () => ({
  apiClient: { get: vi.fn() },
}));

/** Reponse d'un serveur ANTERIEUR a la classification par public : les cles
 * `audiences` / `audience_labels` / `audience_groups` sont absentes. */
const LEGACY_TEMPLATE = {
  id: "europass_classic",
  name: "Europass Classique",
  slug: "europass-classic",
  family: "europass",
  family_label: "Europass / Style européen",
  description: "Structure inspirée d'Europass.",
  target_markets: ["FR"],
  ats_level: "ok",
  photo_allowed: true,
  layout_type: "single",
  columns: 1,
  page_format: "A4",
  supported_languages: ["fr", "en"],
  preview_variant: "europass_classic",
  preview_primary_color: "#1E3A5F",
  preview_accent_color: "#2563EB",
  renderer: "europass",
  active: true,
  display_order: 7,
};

beforeEach(() => {
  vi.clearAllMocks();
});

/**
 * Regression : la bibliotheque plantait ("Cannot read properties of undefined
 * (reading 'slice')" dans TemplateCard) des que le serveur repondait sans les
 * champs de classification - backend pas encore redemarre en developpement,
 * ou deploiement echelonne. Les composants les traitent comme obligatoires
 * parce que le contrat courant les garantit ; c'est au service de tenir cette
 * garantie face a une reponse plus ancienne.
 */
describe("cvTemplatesService - tolérance à un catalogue sans classification", () => {
  it("list complète les champs de public absents plutôt que de les laisser undefined", async () => {
    vi.mocked(apiClient.get).mockResolvedValue([LEGACY_TEMPLATE]);

    const [template] = await cvTemplatesService.list();

    expect(template.audiences).toEqual([]);
    expect(template.audience_labels).toEqual([]);
    expect(template.audience_groups).toEqual([]);
    // Le reste du modele traverse le service intact.
    expect(template.name).toBe("Europass Classique");
    expect(template.renderer).toBe("europass");
  });

  it("list préserve la classification quand le serveur la fournit", async () => {
    vi.mocked(apiClient.get).mockResolvedValue([
      { ...LEGACY_TEMPLATE, audiences: ["student"], audience_labels: ["Étudiant"], audience_groups: ["early_career"] },
    ]);

    const [template] = await cvTemplatesService.list();

    expect(template.audiences).toEqual(["student"]);
    expect(template.audience_groups).toEqual(["early_career"]);
  });

  it("recommendation applique la même garantie au modèle imbriqué", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ template: LEGACY_TEMPLATE, reason: "Vous ciblez l'UE." });

    const result = await cvTemplatesService.recommendation(42);

    expect(result?.template.audience_labels).toEqual([]);
    expect(result?.reason).toBe("Vous ciblez l'UE.");
  });

  it("recommendation reste nulle quand aucun signal fiable n'est disponible", async () => {
    vi.mocked(apiClient.get).mockResolvedValue(null);

    expect(await cvTemplatesService.recommendation(42)).toBeNull();
  });
});
