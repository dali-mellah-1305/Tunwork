import type {
  ContractType,
  CustomSectionKind,
  DatePrecision,
  ExperienceLevel,
  LanguageLevel,
  LanguageScale,
  SkillCategory,
  SkillLevel,
} from "@/types/cv";
import type { AiQuota } from "@/types/cvQuota";

export interface CvImportOtherLink {
  label: string;
  url: string;
}

export interface CvImportPersonalInfo {
  first_name?: string | null;
  last_name?: string | null;
  full_name?: string | null;
  headline?: string | null;
  email?: string | null;
  phone?: string | null;
  birth_date?: string | null;
  age?: number | null;
  address?: string | null;
  postal_code?: string | null;
  city?: string | null;
  region?: string | null;
  country?: string | null;
  driving_license?: string | null;
  nationality?: string | null;
  website_url?: string | null;
  portfolio_url?: string | null;
  linkedin_url?: string | null;
  github_url?: string | null;
  other_links?: CvImportOtherLink[];
}

export interface CvImportExperience {
  job_title: string;
  company: string;
  city?: string | null;
  country?: string | null;
  contract_type?: ContractType | string | null;
  start_date?: string | null;
  start_date_precision?: DatePrecision | null;
  end_date?: string | null;
  end_date_precision?: DatePrecision | null;
  is_current: boolean;
  duration_months?: number | null;
  description?: string | null;
  missions?: string[] | null;
  achievements?: string[] | null;
  technologies?: string[] | null;
}

export interface CvImportEducation {
  degree: string;
  institution: string;
  field_of_study?: string | null;
  city?: string | null;
  country?: string | null;
  start_date?: string | null;
  start_date_precision?: DatePrecision | null;
  end_date?: string | null;
  end_date_precision?: DatePrecision | null;
  is_current?: boolean;
  description?: string | null;
  honors?: string | null;
  projects?: string[] | null;
}

export interface CvImportSkillDetail {
  name: string;
  category?: SkillCategory | string | null;
  level?: SkillLevel | string | null;
  years_experience?: number | null;
}

export interface CvImportLanguage {
  name: string;
  level_scale?: LanguageScale | null;
  level?: LanguageLevel | string | null;
}

export interface CvImportCertification {
  name: string;
  issuer?: string | null;
  issue_date?: string | null;
  issue_date_precision?: DatePrecision | null;
  expiry_date?: string | null;
  expiry_date_precision?: DatePrecision | null;
  credential_id?: string | null;
  url?: string | null;
}

export interface CvImportProject {
  name: string;
  role?: string | null;
  description?: string | null;
  technologies: string[];
  url?: string | null;
  repository_url?: string | null;
  start_date?: string | null;
  start_date_precision?: DatePrecision | null;
  end_date?: string | null;
  end_date_precision?: DatePrecision | null;
  achievements?: string[] | null;
}

export interface CvImportCustomSectionEntry {
  title?: string | null;
  subtitle?: string | null;
  organization?: string | null;
  location?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  description?: string | null;
  url?: string | null;
  extra?: Record<string, unknown> | null;
}

export interface CvImportCustomSection {
  kind: CustomSectionKind | string;
  title: string;
  is_visible?: boolean;
  entries: CvImportCustomSectionEntry[];
}

export interface CvImportFieldEvidence {
  source_text?: string | null;
  page?: number | null;
  bbox?: number[] | null;
  block_id?: string | null;
  layout_confidence?: number | null;
  interpretation_confidence?: number | null;
  /** Confiance de reconnaissance PaddleOCR (moyenne des lignes du bloc). */
  ocr_confidence?: number | null;
}

export interface CvImportDraft {
  personal_info: CvImportPersonalInfo;
  professional_summary?: string | null;
  professional_objective?: string | null;
  target_job_title?: string | null;
  target_job_description?: string | null;
  target_sector?: string | null;
  target_experience_level?: ExperienceLevel | null;
  years_experience?: number | null;
  experiences: CvImportExperience[];
  education: CvImportEducation[];
  /** Contrat historique conserve pour les anciens backends/brouillons. */
  skills: string[];
  /** Representation riche prioritaire lorsqu'elle est presente. */
  skill_details?: CvImportSkillDetail[];
  languages: CvImportLanguage[];
  certifications: CvImportCertification[];
  projects: CvImportProject[];
  custom_sections?: CvImportCustomSection[];
  field_evidence?: Record<string, CvImportFieldEvidence>;
  raw_text: string;
  ai_structured: boolean;
  warnings: string[];
  quota?: AiQuota | null;
  /** Photo d'identite trouvee dans le document (data URL JPEG) ; enregistree seulement si gardee. */
  photo_data_url?: string | null;
}

/** Job d'import (POST /cv/import/jobs puis GET /cv/import/jobs/{job_id}). */
export interface CvImportJob {
  job_id: string;
  status: "queued" | "running" | "done" | "error";
  created_at: string;
  deadline_at: string;
  finished_at?: string | null;
  result?: CvImportDraft | null;
  error?: { status_code: number; message: string; reason?: string | null } | null;
  timings?: Record<string, number> | null;
}
