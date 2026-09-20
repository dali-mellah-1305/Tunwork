import { AI_TIMEOUT_MS, CV_EXPORT_TIMEOUT_MS, CV_IMPORT_TIMEOUT_MS, apiClient } from "@/services/apiClient";
import { newClientId, toWritePayload, withClientIds } from "@/utils/cvClientId";
import type {
  Cv,
  CvCertification,
  CvCustomSection,
  CvEducation,
  CvExperience,
  CvExportFormat,
  CvLanguage,
  CvListItem,
  CvProject,
  CvSkill,
  CvUpdatePayload,
} from "@/types/cv";
import type { CvImportDraft } from "@/types/cvImport";
import type { AtsAnalysisResponse } from "@/types/ats";

/**
 * Le backend ne connait pas `client_id` (identifiant stable cote client pour
 * les listes reordonnables, cf `utils/cvClientId.ts`) : on l'attache ici,
 * juste apres reception, a chaque element repetable d'un CV.
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function hydrateCv(raw: any): Cv {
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

async function importCv(file: File): Promise<CvImportDraft> {
  return apiClient.uploadFile<CvImportDraft>("/cv/import", file, "file", CV_IMPORT_TIMEOUT_MS);
}

async function analyzeAts(cvId: number, jobDescription?: string): Promise<AtsAnalysisResponse> {
  return apiClient.post<AtsAnalysisResponse>(`/cv/${cvId}/ats-analysis`, {
    job_description: jobDescription || undefined,
  });
}

async function uploadPhoto(cvId: number, file: File): Promise<string> {
  const response = await apiClient.uploadFile<{ photo_url: string }>(`/cv/${cvId}/photo`, file);
  return response.photo_url;
}

async function deletePhoto(cvId: number): Promise<Cv> {
  const raw = await apiClient.delete<Cv>(`/cv/${cvId}/photo`);
  return hydrateCv(raw);
}

async function get(cvId: number): Promise<Cv> {
  const raw = await apiClient.get<Cv>(`/cv/${cvId}`);
  return hydrateCv(raw);
}

async function create(name?: string): Promise<Cv> {
  const raw = await apiClient.post<Cv>("/cv", name ? { name } : undefined);
  return hydrateCv(raw);
}

async function exportCv(cvId: number, format: CvExportFormat): Promise<{ blob: Blob; filename: string }> {
  const { blob, filename } = await apiClient.getBlob(`/cv/${cvId}/export?format=${format}`, CV_EXPORT_TIMEOUT_MS);
  return { blob, filename: filename ?? `cv.${format}` };
}

async function duplicate(cvId: number): Promise<Cv> {
  const raw = await apiClient.post<Cv>(`/cv/${cvId}/duplicate`);
  return hydrateCv(raw);
}

async function update(cvId: number, payload: CvUpdatePayload, init?: RequestInit): Promise<Cv> {
  const raw = await apiClient.patch<Cv>(`/cv/${cvId}`, payload, init);
  return hydrateCv(raw);
}

async function replaceExperiences(
  cvId: number,
  items: CvExperience[],
  init?: RequestInit
): Promise<CvExperience[]> {
  const complete = items.filter((item) => item.job_title.trim() && item.company.trim());
  const raw = await apiClient.put<CvExperience[]>(`/cv/${cvId}/experiences`, toWritePayload(complete), init);
  return withClientIds(raw);
}

async function replaceEducation(cvId: number, items: CvEducation[], init?: RequestInit): Promise<CvEducation[]> {
  const complete = items.filter((item) => item.degree.trim() && item.institution.trim());
  const raw = await apiClient.put<CvEducation[]>(`/cv/${cvId}/education`, toWritePayload(complete), init);
  return withClientIds(raw);
}

async function replaceSkills(cvId: number, items: CvSkill[], init?: RequestInit): Promise<CvSkill[]> {
  const complete = items.filter((item) => item.name.trim());
  const raw = await apiClient.put<CvSkill[]>(`/cv/${cvId}/skills`, toWritePayload(complete), init);
  return withClientIds(raw);
}

async function replaceLanguages(cvId: number, items: CvLanguage[], init?: RequestInit): Promise<CvLanguage[]> {
  const complete = items.filter((item) => item.name.trim());
  const raw = await apiClient.put<CvLanguage[]>(`/cv/${cvId}/languages`, toWritePayload(complete), init);
  return withClientIds(raw);
}

async function replaceCertifications(
  cvId: number,
  items: CvCertification[],
  init?: RequestInit
): Promise<CvCertification[]> {
  const complete = items.filter((item) => item.name.trim());
  const raw = await apiClient.put<CvCertification[]>(`/cv/${cvId}/certifications`, toWritePayload(complete), init);
  return withClientIds(raw);
}

async function replaceProjects(cvId: number, items: CvProject[], init?: RequestInit): Promise<CvProject[]> {
  const complete = items.filter((item) => item.name.trim());
  const raw = await apiClient.put<CvProject[]>(`/cv/${cvId}/projects`, toWritePayload(complete), init);
  return withClientIds(raw);
}

async function replaceCustomSections(
  cvId: number,
  sections: CvCustomSection[],
  init?: RequestInit
): Promise<CvCustomSection[]> {
  const payload = sections.map((section) => ({
    kind: section.kind,
    title: section.title,
    is_visible: section.is_visible,
    entries: toWritePayload(section.entries),
  }));
  const raw = await apiClient.put<CvCustomSection[]>(`/cv/${cvId}/custom-sections`, payload, init);
  return raw.map((section) => ({
    ...section,
    client_id: newClientId(),
    entries: withClientIds(section.entries),
  }));
}

export const cvService = {
  list: () => apiClient.get<CvListItem[]>("/cv"),
  create,
  get,
  update,
  remove: (cvId: number) => apiClient.delete<void>(`/cv/${cvId}`),
  duplicate,
  exportCv,
  uploadPhoto,
  deletePhoto,
  importCv,
  analyzeAts,
  replaceExperiences,
  replaceEducation,
  replaceSkills,
  replaceLanguages,
  replaceCertifications,
  replaceProjects,
  replaceCustomSections,
};
