/**
 * Types des lettres de motivation. Champs en snake_case, alignes sur
 * `backend/app/schemas/cover_letter.py` (meme convention que `types/cv.ts`).
 */

import type { AiQuota } from "@/types/cvQuota";

export type LetterType = "classic" | "internship" | "apprenticeship" | "first_job" | "career_change" | "spontaneous";
export type LetterTone = "professional" | "formal" | "dynamic" | "persuasive" | "natural";
export type LetterLanguage = "fr" | "en";
export type LetterLength = "short" | "standard" | "detailed";
export type RefineAction = "improve" | "shorten" | "expand" | "change_tone";
export type LetterExportFormat = "pdf" | "docx";

/** Limites miroir de `backend/app/schemas/cover_letter.py`. */
export const LETTER_LIMITS = {
  freeText: 1000,
  jobContext: 4000,
  name: 200,
  subject: 200,
  salutation: 200,
  closing: 400,
  body: 8000,
} as const;

export interface LetterSender {
  full_name?: string | null;
  email?: string | null;
  phone?: string | null;
  address?: string | null;
  location?: string | null;
  city?: string | null;
  country?: string | null;
}

export interface CoverLetter {
  id: number;
  cv_id: number | null;
  job_offer_id: number | null;
  job_title: string;
  company_name: string | null;
  company_location: string | null;
  job_source_url: string | null;
  letter_type: LetterType;
  tone: LetterTone;
  language: LetterLanguage;
  length: LetterLength;
  motivation: string | null;
  additional_instructions: string | null;
  sender: LetterSender;
  subject: string;
  salutation: string;
  body: string;
  closing: string;
  created_at: string;
  updated_at: string;
}

export interface CoverLetterListItem {
  id: number;
  job_title: string;
  company_name: string | null;
  letter_type: LetterType;
  language: LetterLanguage;
  created_at: string;
  updated_at: string;
}

export interface GenerateLetterPayload {
  cv_id: number;
  job_offer_id?: number | null;
  job_url?: string | null;
  job_title?: string | null;
  company_name?: string | null;
  job_context?: string | null;
  letter_type: LetterType;
  tone: LetterTone;
  language: LetterLanguage;
  length: LetterLength;
  motivation?: string | null;
  additional_instructions?: string | null;
  /** Regeneration : remplace le contenu de cette lettre au lieu d'en creer une nouvelle. */
  letter_id?: number | null;
}

export interface GenerateLetterResponse {
  letter: CoverLetter;
  quota: AiQuota;
}

export interface RefineLetterPayload {
  action: RefineAction;
  tone?: LetterTone;
  /** Texte COURANT de l'editeur (modifications manuelles comprises). */
  body: string;
}

export interface LetterContentPayload {
  subject: string;
  salutation: string;
  body: string;
  closing: string;
}
