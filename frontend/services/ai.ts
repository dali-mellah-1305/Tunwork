import { AI_TIMEOUT_MS, apiClient } from "@/services/apiClient";
import type {
  AiGenerateRequest,
  AiGenerateResponse,
  AiStatus,
  AiSuggestionResponse,
  RewriteAction,
  SummaryStyle,
} from "@/types/ai";

// L'assistant guide enchaine plusieurs appels IA sequentiels cote backend
// (resume + jusqu'a 3 experiences) : chaque appel individuel observe environ
// 30 a 60s avec le fournisseur configure, d'ou une marge plus large ici.
const AI_GENERATE_TIMEOUT_MS = 240000;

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

  // `generationId` (en-tete X-Generation-Id) protege contre un double envoi de
  // la meme action utilisateur consommant deux essais de quota, voir
  // 3_Essaies.md section G.
  generate: (payload: AiGenerateRequest, generationId?: string) =>
    apiClient.post<AiGenerateResponse>(
      "/ai/generate",
      payload,
      generationId ? { headers: { "X-Generation-Id": generationId } } : undefined,
      AI_GENERATE_TIMEOUT_MS
    ),
};
