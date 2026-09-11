/**
 * Catalogues et rapports des quatre boutons d'amélioration.
 *
 * Les catalogues (palettes, polices, options) sont servis par l'API et jamais
 * codés en dur ici : ils doivent pouvoir évoluer sans redéploiement du client,
 * et leurs libellés restent alignés avec les fragments de consigne côté
 * serveur.
 */

import type { CheckedProposal } from "@/types/cvVersion";
import type { CvSectionKey, DesignSettings } from "@/types/cv";
import type { AiQuota } from "@/types/cvQuota";

/** `safe` : lu sans difficulté par les ATS · `ok` : sans problème connu · `risk` : peut gêner. */
export type AtsLevel = "safe" | "ok" | "risk";

export type CountryProfile = "FR" | "DE" | "TN" | "UK" | "US" | "CA" | "INT";

// --- Design -----------------------------------------------------------------

export interface Palette {
  key: string;
  label: string;
  primary: string;
  accent: string;
  text: string;
  register: string;
  ats: AtsLevel;
}

export interface FontPair {
  key: string;
  label: string;
  heading: string;
  body: string;
  register: string;
  ats: AtsLevel;
}

export interface LayoutOption {
  key: string;
  label: string;
  description: string;
  ats: AtsLevel;
}

export interface VisualToggle {
  key: keyof DesignSettings;
  label: string;
  caution: string | null;
}

export interface DensityControl {
  key: string;
  label: string;
  control: "slider" | "segmented";
  min?: number;
  max?: number;
  step?: number;
  unit?: string;
  default: number | string;
  options?: { value: string; label: string }[];
}

export interface SectionOrderPreset {
  key: string;
  label: string;
  hint: string;
  order: CvSectionKey[];
}

export interface StyleCatalog {
  palettes: Palette[];
  font_pairs: FontPair[];
  layouts: LayoutOption[];
  layout_ats_warning: string;
  visual_toggles: VisualToggle[];
  density_controls: DensityControl[];
  section_order_presets: SectionOrderPreset[];
  section_labels: Record<string, string>;
}

export interface ContrastCheck {
  color: string;
  ratio: number;
  passes: boolean;
  suggestion: string | null;
}

// --- Contenu et Forme -------------------------------------------------------

export interface CatalogOption {
  key: string;
  label: string;
  hint: string | null;
  /** Traité en code, sans assistant : pré-coché et regroupé dans la liste. */
  deterministic: boolean;
}

export interface CatalogGroup {
  key: string;
  label: string;
  hint: string | null;
  options: CatalogOption[];
}

export interface CatalogParameter {
  key: string;
  label: string;
  default: string;
  options: { value: string; label: string; hint: string | null }[];
}

export interface ImproveCatalog {
  groups: CatalogGroup[];
  parameters: CatalogParameter[];
  free_note_max_length: number;
  sections?: { key: string; label: string }[];
  experiences?: { order_index: number; label: string; is_current: boolean }[];
}

export interface MissingInfo {
  target: string;
  question: string;
}

export interface ImproveResult {
  proposals: CheckedProposal[];
  missing_info: MissingInfo[];
  deterministic_count: number;
  ai_available: boolean;
  /** Absent quand aucun essai n'a ete reserve pour cette reponse (voir 3_Essaies.md). */
  quota?: AiQuota | null;
}

// --- Audit ------------------------------------------------------------------

export type Severity = "blocking" | "important" | "minor";

export interface AuditIssue {
  id: string;
  category: string;
  category_label: string;
  severity: Severity;
  title: string;
  detail: string;
  target: string | null;
  fix_mode: "auto" | "choice" | "redirect" | "none";
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  fix: Record<string, any> | null;
}

export type SubScoreKey =
  | "structure"
  | "ats"
  | "redaction"
  | "impact"
  | "skills"
  | "clarity"
  | "relevance"
  | "personalization";

export interface SubScore {
  /** `null` = non évaluable dans l'état actuel (jamais de valeur inventée). */
  value: number | null;
  label: string;
  unavailable_reason: string | null;
}

export interface AuditReport {
  score: number;
  country: CountryProfile;
  country_label: string;
  counts: Record<Severity, number>;
  issues: AuditIssue[];
  /** Faux tant que la dépendance de correction orthographique n'est pas installée. */
  spellcheck_available: boolean;
  /** Fusion avec l'ancien score ATS : sous-scores à 8 axes (voir `cv_scorecard_service`). */
  sub_scores: Record<SubScoreKey, SubScore>;
  matched_keywords: string[];
  missing_keywords: string[];
  has_quantified_results: boolean;
  chronology_consistent: boolean;
}

export const COUNTRY_OPTIONS: { value: CountryProfile; label: string }[] = [
  { value: "FR", label: "France" },
  { value: "DE", label: "Allemagne" },
  { value: "TN", label: "Tunisie" },
  { value: "UK", label: "Royaume-Uni" },
  { value: "US", label: "États-Unis" },
  { value: "CA", label: "Canada" },
  { value: "INT", label: "International" },
];

export const SEVERITY_LABELS: Record<Severity, string> = {
  blocking: "Bloquant",
  important: "Important",
  minor: "Mineur",
};
