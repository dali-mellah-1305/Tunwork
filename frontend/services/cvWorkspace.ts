import { apiClient, AI_TIMEOUT_MS } from "./apiClient";
import type { Cv } from "@/types/cv";

export type Tone = "professional" | "executive" | "creative" | "concise" | "impactful";
export interface WorkspaceProposal { content: Partial<Cv> & { photo_data?: string | null }; expected_updated_at: string; warnings?: string[] }
export const cvWorkspace = {
  compose: (id: number, prompt: string, tone: Tone, language: string, onePageFit: boolean) =>
    apiClient.post<WorkspaceProposal>(`/cv/${id}/compose`, { prompt, tone, language, one_page_fit: onePageFit }, undefined, AI_TIMEOUT_MS),
  importJson: (id: number, text: string) => apiClient.post<WorkspaceProposal>(`/cv/${id}/import-json`, { text }),
  apply: (id: number, proposal: WorkspaceProposal) => apiClient.put<Cv>(`/cv/${id}/content`, proposal),
};
