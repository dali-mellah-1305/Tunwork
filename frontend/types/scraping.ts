export type PeriodMode = "today" | "custom";
export type ScrapingRunStatus = "running" | "success" | "partial_success" | "failed";

export interface ScrapingStartPayload {
  sources: string[];
  period_mode: PeriodMode;
  start_date?: string;
  end_date?: string;
}

export interface ScrapingStartResult {
  source: string;
  run_id: number | null;
  status: ScrapingRunStatus | null;
  error: string | null;
}

export interface ScrapingStartResponse {
  results: ScrapingStartResult[];
}

export interface ScrapingRun {
  id: number;
  source: string;
  status: ScrapingRunStatus;
  started_at: string;
  finished_at: string | null;
  period_mode: PeriodMode;
  requested_start_date: string | null;
  requested_end_date: string | null;
  pages_processed: number;
  offers_found: number;
  offers_created: number;
  offers_updated: number;
  offers_unchanged: number;
  duplicates_found: number;
  offers_failed: number;
  offers_out_of_range: number;
  error_count: number;
  last_error: string | null;
  errors_sample: string[];
  created_by: number;
}

export interface PaginatedScrapingRuns {
  items: ScrapingRun[];
  total: number;
  page: number;
  page_size: number;
}

export interface ScrapingSourceInfo {
  slug: string;
  label: string;
}
