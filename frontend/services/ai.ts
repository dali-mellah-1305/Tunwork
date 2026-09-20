import { AI_TIMEOUT_MS, apiClient } from "@/services/apiClient";
import type {
  AiStatus,
  AiSuggestionResponse,
  RewriteAction,
  SummaryStyle,
} from "@/types/ai";

export const aiService = {
  getStatus: () => apiClient.get<AiStatus>("/ai/status"),

  generateSummary: (cvId: number, style: SummaryStyle) =>
    apiClient.post<AiSuggestionResponse>("/ai/summary", { cv_id: cvId, style }, undefined, AI_TIMEOUT_MS),

  rewrite: (text: string, action: RewriteAction, context?: string) =>
    apiClient.post<AiSuggestionResponse>("/ai/rewrite", { text, action, context }, undefined, AI_TIMEOUT_MS),

  improveExperience: (payload: {
    job_title: string;
    company: string;
    description: string;
    missions?: string[] | null;
    achievements?: string[] | null;
  }) => apiClient.post<AiSuggestionResponse>("/ai/experience/improve", payload, undefined, AI_TIMEOUT_MS),

};
