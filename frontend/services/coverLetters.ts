import { AI_TIMEOUT_MS, CV_EXPORT_TIMEOUT_MS, apiClient } from "@/services/apiClient";
import type {
  CoverLetter,
  CoverLetterListItem,
  GenerateLetterPayload,
  GenerateLetterResponse,
  LetterContentPayload,
  LetterExportFormat,
  RefineLetterPayload,
} from "@/types/coverLetter";

async function exportLetter(
  letterId: number,
  format: LetterExportFormat
): Promise<{ blob: Blob; filename: string }> {
  const { blob, filename } = await apiClient.getBlob(
    `/cover-letters/${letterId}/export?format=${format}`,
    CV_EXPORT_TIMEOUT_MS
  );
  return { blob, filename: filename ?? `Lettre_Motivation.${format}` };
}

export const coverLettersService = {
  generate: (payload: GenerateLetterPayload) =>
    apiClient.post<GenerateLetterResponse>("/cover-letters/generate", payload, undefined, AI_TIMEOUT_MS),
  refine: (letterId: number, payload: RefineLetterPayload) =>
    apiClient.post<{ body: string }>(`/cover-letters/${letterId}/refine`, payload, undefined, AI_TIMEOUT_MS),
  list: () => apiClient.get<{ items: CoverLetterListItem[] }>("/cover-letters").then((response) => response.items),
  get: (letterId: number) => apiClient.get<CoverLetter>(`/cover-letters/${letterId}`),
  update: (letterId: number, content: LetterContentPayload) =>
    apiClient.put<CoverLetter>(`/cover-letters/${letterId}`, content),
  remove: (letterId: number) => apiClient.delete<void>(`/cover-letters/${letterId}`),
  export: exportLetter,
};
