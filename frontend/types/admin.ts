import type { User } from "@/types";

export interface AdminDashboardStats {
  total_users: number;
  total_admins: number;
}

export interface RegistrationPoint {
  date: string;
  count: number;
}

export interface RegistrationsSeries {
  days: number;
  points: RegistrationPoint[];
}

export interface PaginatedUsers {
  items: User[];
  total: number;
  page: number;
  page_size: number;
}

export interface AdminProfileUpdatePayload {
  full_name?: string;
  email?: string;
  current_password?: string;
  new_password?: string;
}

export interface AiUsagePeriodTotals {
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  calls: number;
}

export interface AiUsageSummary {
  today: AiUsagePeriodTotals;
  month: AiUsagePeriodTotals;
}

export interface AiUsageCandidateRow {
  user_id: number;
  full_name: string;
  email: string;
  today_tokens: number;
  week_tokens: number;
  month_tokens: number;
}

export interface PaginatedAiUsageByCandidate {
  items: AiUsageCandidateRow[];
  total: number;
  page: number;
  page_size: number;
}

export interface AiUsageModelRow {
  provider: string;
  model: string;
  today_tokens: number;
  month_tokens: number;
  is_cavi_model?: boolean;
  is_configured?: boolean;
}

export interface AiUsageByModelSeries {
  items: AiUsageModelRow[];
}

export type ScrapingStatusValue = "idle" | "running" | "success" | "partial_success" | "failed";

export interface ScrapingStatus {
  configured: boolean;
  status: ScrapingStatusValue;
  last_run_at: string | null;
  next_run_at: string | null;
  last_duration_seconds: number | null;
  jobs_fetched: number | null;
  new_jobs: number | null;
  error_count: number | null;
  sources: string[];
  recent_logs: string[];
}
