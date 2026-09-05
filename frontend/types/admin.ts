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
