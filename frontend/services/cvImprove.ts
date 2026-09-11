import { AI_TIMEOUT_MS, apiClient } from "@/services/apiClient";
import { newClientId, withClientIds } from "@/utils/cvClientId";
import type { Cv, CvSectionKey, DesignSettings } from "@/types/cv";
import type {
  AuditReport,
  ContrastCheck,
  CountryProfile,
  ImproveCatalog,
  ImproveResult,
  StyleCatalog,
} from "@/types/cvImprove";
import type { CheckedProposal } from "@/types/cvVersion";

// Une amélioration peut toucher plusieurs blocs en un seul appel : même marge
// que les autres appels IA du projet.
const IMPROVE_TIMEOUT_MS = 240000;

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function hydrateCv(raw: any): Cv {
  return {
    ...raw,
    experiences: withClientIds(raw.experiences ?? []),
    education_entries: withClientIds(raw.education_entries ?? []),
    skills: withClientIds(raw.skills ?? []),
    languages: withClientIds(raw.languages ?? []),
    certifications: withClientIds(raw.certifications ?? []),
    projects: withClientIds(raw.projects ?? []),
    custom_sections: (raw.custom_sections ?? []).map(
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      (section: any) => ({
        ...section,
        client_id: newClientId(),
        entries: withClientIds(section.entries ?? []),
      })
    ),
  };
}

// --- Bouton Design ----------------------------------------------------------

export interface StyleUpdate {
  design_settings?: Partial<DesignSettings>;
  sections_order?: CvSectionKey[];
  hidden_sections?: CvSectionKey[];
  /** Modele de la bibliotheque de gabarits : le serveur fusionne son preset dans design_settings. */
  template_id?: string;
  label?: string;
}

async function styleCatalog(cvId: number): Promise<StyleCatalog> {
  return apiClient.get<StyleCatalog>(`/cv/${cvId}/style/catalog`);
}

async function checkContrast(cvId: number, color: string): Promise<ContrastCheck> {
  return apiClient.get<ContrastCheck>(`/cv/${cvId}/style/contrast?color=${encodeURIComponent(color)}`);
}

/** Applique des réglages de mise en forme. Aucun appel IA : le retour est immédiat. */
async function updateStyle(cvId: number, update: StyleUpdate): Promise<Cv> {
  return hydrateCv(await apiClient.patch<Cv>(`/cv/${cvId}/style`, update));
}

/**
 * Réglages qu'appliquerait un modèle, SANS rien enregistrer — ce qui permet
 * d'afficher un aperçu fidèle avant confirmation.
 *
 * Indispensable : l'identité visuelle d'un modèle ne tient pas qu'à son
 * composant de rendu, elle vient surtout de son preset (couleurs, police,
 * colonnes, frise). Un aperçu qui ne changerait que `template_id`
 * afficherait le bon gabarit avec l'ancien habillage. Le serveur calcule
 * cette fusion avec le même code que `PATCH /style`, donc l'aperçu ne peut
 * pas diverger de ce que produira la sélection.
 */
async function previewStyle(cvId: number, templateId: string): Promise<DesignSettings> {
  return apiClient.get<DesignSettings>(
    `/cv/${cvId}/style/preview?template_id=${encodeURIComponent(templateId)}`
  );
}

// --- Boutons Contenu et Forme -----------------------------------------------

export interface ContentRequest {
  sections: string[];
  experience_indexes?: number[] | null;
  options: string[];
  intensity?: string;
  tone?: string;
  length?: string;
  target_role?: string;
  job_description?: string;
  free_note?: string | null;
}

export interface FormRequest {
  sections: string[];
  experience_indexes?: number[] | null;
  options: string[];
  bullet_length?: string;
  vocabulary?: string;
  register?: string;
  free_note?: string | null;
}

async function contentCatalog(cvId: number): Promise<ImproveCatalog> {
  return apiClient.get<ImproveCatalog>(`/cv/${cvId}/options/content`);
}

async function formCatalog(cvId: number): Promise<ImproveCatalog> {
  return apiClient.get<ImproveCatalog>(`/cv/${cvId}/options/form`);
}

// En-tete d'idempotence du quota (voir 3_Essaies.md section G) : deux appels
// portant le meme `generationId` (ex. Contenu + Forme declenches par le meme
// clic, voir QuickImprovePanel) ne consomment qu'un seul essai cote backend.
function generationHeaders(generationId?: string): RequestInit | undefined {
  return generationId ? { headers: { "X-Generation-Id": generationId } } : undefined;
}

async function improveContent(cvId: number, payload: ContentRequest, generationId?: string): Promise<ImproveResult> {
  return apiClient.post<ImproveResult>(
    `/cv/${cvId}/improve/content`,
    payload,
    generationHeaders(generationId),
    IMPROVE_TIMEOUT_MS
  );
}

async function improveForm(cvId: number, payload: FormRequest, generationId?: string): Promise<ImproveResult> {
  return apiClient.post<ImproveResult>(
    `/cv/${cvId}/improve/form`,
    payload,
    generationHeaders(generationId),
    IMPROVE_TIMEOUT_MS
  );
}

// --- Bouton Analyser (Audit + ATS fusionnés) --------------------------------

async function audit(cvId: number, country?: CountryProfile, jobDescription?: string): Promise<AuditReport> {
  const params = new URLSearchParams();
  if (country) params.set("country", country);
  if (jobDescription) params.set("job_description", jobDescription);
  const query = params.toString();
  return apiClient.get<AuditReport>(`/cv/${cvId}/audit${query ? `?${query}` : ""}`);
}

/** Convertit les anomalies auto-corrigeables en propositions. N'écrit rien. */
async function auditFix(
  cvId: number,
  issueIds: string[],
  country?: CountryProfile
): Promise<CheckedProposal[]> {
  const response = await apiClient.post<{ proposals: CheckedProposal[] }>(`/cv/${cvId}/audit/fix`, {
    issue_ids: issueIds,
    country,
  });
  return response.proposals;
}

export const cvImproveService = {
  styleCatalog,
  checkContrast,
  updateStyle,
  previewStyle,
  contentCatalog,
  formCatalog,
  improveContent,
  improveForm,
  audit,
  auditFix,
};

export { AI_TIMEOUT_MS };
