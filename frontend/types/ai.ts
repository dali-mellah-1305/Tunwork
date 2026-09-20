export type SummaryStyle = "professionnel" | "concis" | "moderne" | "dynamique" | "management" | "technique";
export type RewriteAction = "reformulate" | "shorten" | "professional" | "fix_spelling" | "ats_optimize";

export interface AiStatus {
  configured: boolean;
}

export interface AiSuggestionResponse {
  suggestion: string;
}
