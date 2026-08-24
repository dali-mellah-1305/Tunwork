/**
 * Types des offres recommandees. Champs en snake_case, alignes sur
 * `backend/app/schemas/job.py` (meme convention que `types/cv.ts`).
 */

export interface JobMatchBreakdown {
  skills: number;
  semantic: number;
  experience: number;
  education: number;
  location: number;
  title: number;
}

export interface RecommendedJob {
  job_title: string;
  company: string;
  location?: string | null;
  contract_type?: string | null;
  experience_level?: string | null;
  education_level?: string | null;
  category?: string | null;
  description_excerpt: string;
  required_skills: string[];
  job_url: string;
  publication_date?: string | null;

  score: number;
  matched_skills: string[];
  missing_skills: string[];
  reasons: string[];
  breakdown: JobMatchBreakdown;
}
