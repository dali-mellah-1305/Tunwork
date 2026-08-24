export interface AtsAnalysisResponse {
  score: number;
  matched_keywords: string[];
  missing_keywords: string[];
  missing_sections: string[];
  length_feedback: string;
  readability_feedback: string;
  has_quantified_results: boolean;
  chronology_consistent: boolean;
  recommendations: string[];
}
