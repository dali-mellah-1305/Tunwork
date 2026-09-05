import { apiClient } from "@/services/apiClient";
import type { JobOfferPublic, PaginatedJobOffersPublic } from "@/types/jobOffer";

export interface PublicJobFilters {
  search?: string;
  category?: string;
  location?: string;
  contractType?: string;
}

function publicJobsQuery(page: number, pageSize: number, filters: PublicJobFilters = {}): string {
  const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  if (filters.search) params.set("search", filters.search);
  if (filters.category) params.set("category", filters.category);
  if (filters.location) params.set("location", filters.location);
  if (filters.contractType) params.set("contract_type", filters.contractType);
  return params.toString();
}

export const jobOffersService = {
  list: (page: number, pageSize: number, filters?: PublicJobFilters) =>
    apiClient.get<PaginatedJobOffersPublic>(`/jobs?${publicJobsQuery(page, pageSize, filters)}`),
  get: (offerId: number) => apiClient.get<JobOfferPublic>(`/jobs/${offerId}`),
  listCategories: () => apiClient.get<string[]>("/job-categories"),
};
