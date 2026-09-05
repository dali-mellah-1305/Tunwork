export type JobOfferStatus = "ACTIVE" | "INACTIVE" | "EXPIRED";

export interface JobOfferListItem {
  id: number;
  title: string;
  company_name: string | null;
  category: string | null;
  location: string | null;
  contract_type: string | null;
  publication_date: string | null;
  source: string;
  status: JobOfferStatus;
}

export interface JobOfferPublic {
  id: number;
  title: string;
  company_name: string | null;
  description_html: string | null;
  category: string | null;
  location: string | null;
  contract_type: string | null;
  experience_level: string | null;
  education_level: string | null;
  skills: string[];
  publication_date: string | null;
  expiration_date: string | null;
  source: string;
  source_url: string;
  status: JobOfferStatus;
}

export interface PaginatedJobOffersPublic {
  items: JobOfferListItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface JobOfferAdmin extends JobOfferPublic {
  description_text: string | null;
  source_reference: string | null;
  external_id: string | null;
  admin_locked_fields: string[];
  last_seen_at: string;
  scraped_at: string;
  created_at: string;
  updated_at: string;
}

export interface PaginatedJobOffersAdmin {
  items: JobOfferAdmin[];
  total: number;
  page: number;
  page_size: number;
}

export interface JobOfferUpdatePayload {
  title?: string;
  company_name?: string;
  description_html?: string;
  category?: string;
  location?: string;
  contract_type?: string;
  experience_level?: string;
  education_level?: string;
  skills?: string[];
  expiration_date?: string | null;
  status?: JobOfferStatus;
}
