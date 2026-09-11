import { apiClient } from "@/services/apiClient";
import type { User } from "@/types";
import type {
  AdminDashboardStats,
  AdminProfileUpdatePayload,
  AiUsageByModelSeries,
  AiUsageSummary,
  PaginatedAiUsageByCandidate,
  PaginatedUsers,
  RegistrationsSeries,
  ScrapingStatus,
} from "@/types/admin";
import type { JobOfferAdmin, JobOfferStatus, JobOfferUpdatePayload, PaginatedJobOffersAdmin } from "@/types/jobOffer";
import type { PaginatedAdminNotifications } from "@/types/notification";
import type {
  PaginatedScrapingRuns,
  ScrapingRun,
  ScrapingSourceInfo,
  ScrapingStartPayload,
  ScrapingStartResponse,
} from "@/types/scraping";

function usersQuery(page: number, pageSize: number, search?: string): string {
  const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  if (search) params.set("search", search);
  return params.toString();
}

function runsQuery(page: number, pageSize: number, source?: string): string {
  const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  if (source) params.set("source", source);
  return params.toString();
}

interface JobOffersAdminFilters {
  search?: string;
  category?: string;
  source?: string;
  status?: JobOfferStatus;
  dateFrom?: string;
  dateTo?: string;
}

function jobOffersAdminQuery(page: number, pageSize: number, filters: JobOffersAdminFilters = {}): string {
  const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  if (filters.search) params.set("search", filters.search);
  if (filters.category) params.set("category", filters.category);
  if (filters.source) params.set("source", filters.source);
  if (filters.status) params.set("status", filters.status);
  if (filters.dateFrom) params.set("date_from", filters.dateFrom);
  if (filters.dateTo) params.set("date_to", filters.dateTo);
  return params.toString();
}

export const adminService = {
  getDashboardStats: () => apiClient.get<AdminDashboardStats>("/admin/dashboard"),
  getRegistrations: (days: number) =>
    apiClient.get<RegistrationsSeries>(`/admin/dashboard/registrations?days=${days}`),
  getProfile: () => apiClient.get<User>("/admin/profile"),
  updateProfile: (payload: AdminProfileUpdatePayload) => apiClient.patch<User>("/admin/profile", payload),
  listUsers: (page: number, pageSize: number, search?: string) =>
    apiClient.get<PaginatedUsers>(`/admin/users?${usersQuery(page, pageSize, search)}`),
  getScrapingStatus: () => apiClient.get<ScrapingStatus>("/admin/scraping/status"),

  // --- Consommation de tokens IA ---
  getAiUsageSummary: () => apiClient.get<AiUsageSummary>("/admin/ai-usage/summary"),
  getAiUsageByCandidate: (page: number, pageSize: number) =>
    apiClient.get<PaginatedAiUsageByCandidate>(
      `/admin/ai-usage/by-candidate?page=${page}&page_size=${pageSize}`
    ),
  getAiUsageByModel: () => apiClient.get<AiUsageByModelSeries>("/admin/ai-usage/by-model"),

  // --- Web scraping ---
  listScrapingSources: () => apiClient.get<ScrapingSourceInfo[]>("/admin/scraping/sources"),
  startScraping: (payload: ScrapingStartPayload) =>
    apiClient.post<ScrapingStartResponse>("/admin/scraping/start", payload),
  listScrapingRuns: (page: number, pageSize: number, source?: string) =>
    apiClient.get<PaginatedScrapingRuns>(`/admin/scraping/runs?${runsQuery(page, pageSize, source)}`),
  getScrapingRun: (runId: number) => apiClient.get<ScrapingRun>(`/admin/scraping/runs/${runId}`),
  listNotifications: (page: number, pageSize: number, unreadOnly?: boolean) =>
    apiClient.get<PaginatedAdminNotifications>(
      `/admin/scraping/notifications?page=${page}&page_size=${pageSize}${unreadOnly ? "&unread_only=true" : ""}`
    ),
  markNotificationRead: (notificationId: number) =>
    apiClient.patch(`/admin/scraping/notifications/${notificationId}`),

  // --- Gestion des offres scrapees ---
  listJobOffers: (page: number, pageSize: number, filters?: JobOffersAdminFilters) =>
    apiClient.get<PaginatedJobOffersAdmin>(`/admin/jobs?${jobOffersAdminQuery(page, pageSize, filters)}`),
  listJobCategories: () => apiClient.get<string[]>("/admin/jobs/categories"),
  getJobOffer: (offerId: number) => apiClient.get<JobOfferAdmin>(`/admin/jobs/${offerId}`),
  updateJobOffer: (offerId: number, payload: JobOfferUpdatePayload) =>
    apiClient.patch<JobOfferAdmin>(`/admin/jobs/${offerId}`, payload),
  deleteJobOffer: (offerId: number) => apiClient.delete<void>(`/admin/jobs/${offerId}`),
};
