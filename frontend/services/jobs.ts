import { apiClient } from "@/services/apiClient";
import type { RecommendedJob } from "@/types/jobs";

async function getRecommended(cvId: number): Promise<RecommendedJob[]> {
  return apiClient.get<RecommendedJob[]>(`/cv/${cvId}/recommended-jobs`);
}

export const jobsService = {
  getRecommended,
};
