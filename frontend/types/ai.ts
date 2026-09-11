import type { AiQuota } from "@/types/cvQuota";

export type SummaryStyle = "professionnel" | "concis" | "moderne" | "dynamique" | "management" | "technique";
export type RewriteAction = "reformulate" | "shorten" | "professional" | "fix_spelling" | "ats_optimize";
export type AiExperienceLevel = "etudiant" | "junior" | "confirme" | "senior" | "manager";

export interface AiStatus {
  configured: boolean;
}

export interface AiSuggestionResponse {
  suggestion: string;
}

export interface AiGenerateRequest {
  cv_id: number;
  target_job_title?: string;
  experience_level?: AiExperienceLevel;
  sector?: string;
  target_job_description?: string;
  language?: string;
  style?: SummaryStyle;
}

export interface AiGenerateSuggestion {
  target: string;
  suggestion: string;
}

export interface AiGenerateResponse {
  suggestions: AiGenerateSuggestion[];
  flags: string[];
  quota?: AiQuota | null;
}
