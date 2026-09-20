/**
 * Types du domaine CV. Les champs suivent le nom exact des schemas Pydantic
 * du backend (snake_case), comme le fait deja `types/index.ts` pour l'auth.
 *
 * `client_id` est un identifiant genere cote client (crypto.randomUUID) pour
 * les listes reordonnables : les endpoints de remplacement en masse
 * suppriment/recreent les lignes a chaque sauvegarde, donc l'id serveur
 * change a chaque autosave et ne peut pas servir de cle React/dnd-kit.
 */

export type CvStatus = "draft" | "completed";

export type CvExportFormat = "pdf" | "docx" | "png" | "jpeg";

export type ContractType =
  | "cdi"
  | "cdd"
  | "stage"
  | "alternance"
  | "freelance"
  | "interim"
  | "benevolat"
  | "autre";

export type SkillCategory =
  | "technique"
  | "metier"
  | "management"
  | "outils"
  | "soft_skills"
  | "langage"
  | "framework"
  | "bibliotheque"
  | "base_de_donnees"
  | "cloud"
  | "devops"
  | "outil"
  | "methodologie"
  | "systeme"
  | "fonctionnel"
  | "soft_skill"
  | "autre";
export type SkillLevel = "debutant" | "intermediaire" | "avance" | "expert";

/** Precision d'une date dont la valeur SQL reste une date ISO complete. */
export type DatePrecision = "day" | "month" | "year";

export type LanguageScale = "descriptive" | "cecrl";
export type LanguageLevel =
  | "debutant"
  | "intermediaire"
  | "professionnel"
  | "courant"
  | "bilingue"
  | "maternelle"
  | "A1"
  | "A2"
  | "B1"
  | "B2"
  | "C1"
  | "C2";

export type CustomSectionKind =
  | "benevolat"
  | "associations"
  | "publications"
  | "conferences"
  | "prix"
  | "interets"
  | "references"
  | "formations_complementaires"
  | "activites"
  | "custom";

export type ExperienceLevel = "etudiant" | "junior" | "confirme" | "senior" | "manager";

export interface OtherLink {
  label: string;
  url: string;
}

export interface DesignSettings {
  visual_style: string;
  palette_key?: string | null;
  primary_color?: string | null;
  accent_color?: string | null;
  text_color?: string | null;
  font_pair_key?: string | null;
  font?: string | null;
  heading_font?: string | null;
  font_size?: string | null;
  density?: string | null;
  body_size_pt?: number | null;
  line_height?: string | null;
  margins?: string | null;
  section_gap_px?: number | null;
  target_length?: "one_page" | "two_pages" | "auto" | null;
  layout?: "single" | "two_column" | "sidebar" | "header_band" | null;
  columns: number;
  show_photo?: boolean | null;
  show_contact_icons?: boolean | null;
  show_skill_bars?: boolean | null;
  show_section_dividers?: boolean | null;
  show_timeline?: boolean | null;
  show_page_numbers?: boolean | null;
  show_watermark?: boolean | null;
}

export const DEFAULT_DESIGN_SETTINGS: DesignSettings = {
  visual_style: "default",
  primary_color: null,
  font: null,
  font_size: null,
  density: null,
  columns: 1,
};

/** Miroir de `DEFAULT_TEMPLATE_ID` (backend/app/models_mongo/cv.py) : le
 * modele de repli, celui le plus proche du flux historique une colonne. */
export const DEFAULT_TEMPLATE_ID = "europass_classic";

interface WithClientId {
  client_id: string;
  id?: number;
}

export interface CvExperience extends WithClientId {
  job_title: string;
  company: string;
  city?: string | null;
  country?: string | null;
  contract_type?: ContractType | null;
  start_date?: string | null;
  start_date_precision?: DatePrecision | null;
  end_date?: string | null;
  end_date_precision?: DatePrecision | null;
  is_current: boolean;
  description?: string | null;
  missions?: string[] | null;
  achievements?: string[] | null;
  technologies?: string[] | null;
}

export interface CvEducation extends WithClientId {
  degree: string;
  institution: string;
  field_of_study?: string | null;
  city?: string | null;
  country?: string | null;
  start_date?: string | null;
  start_date_precision?: DatePrecision | null;
  end_date?: string | null;
  end_date_precision?: DatePrecision | null;
  is_current: boolean;
  description?: string | null;
  honors?: string | null;
  projects?: string[] | null;
}

export interface CvSkill extends WithClientId {
  name: string;
  category: SkillCategory;
  category_label?: string | null;
  level?: SkillLevel | null;
  years_experience?: number | null;
}

export interface CvLanguage extends WithClientId {
  name: string;
  level_scale: LanguageScale;
  level?: LanguageLevel | null;
}

export interface CvCertification extends WithClientId {
  name: string;
  issuer?: string | null;
  issue_date?: string | null;
  issue_date_precision?: DatePrecision | null;
  expiry_date?: string | null;
  expiry_date_precision?: DatePrecision | null;
  credential_id?: string | null;
  url?: string | null;
}

export interface CvProject extends WithClientId {
  name: string;
  role?: string | null;
  description?: string | null;
  technologies?: string[] | null;
  url?: string | null;
  repository_url?: string | null;
  start_date?: string | null;
  start_date_precision?: DatePrecision | null;
  end_date?: string | null;
  end_date_precision?: DatePrecision | null;
  achievements?: string[] | null;
}

export interface CvCustomSectionEntry extends WithClientId {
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

export interface CvCustomSection extends WithClientId {
  kind: CustomSectionKind;
  title: string;
  is_visible: boolean;
  entries: CvCustomSectionEntry[];
}

export const CV_SECTION_KEYS = [
  "summary",
  "experiences",
  "education",
  "skills",
  "languages",
  "certifications",
  "projects",
  "custom",
] as const;

export type CvSectionKey = (typeof CV_SECTION_KEYS)[number];

export interface CvListItem {
  id: number;
  name: string;
  status: CvStatus;
  completeness_score: number;
  updated_at: string;
}

export interface Cv {
  id: number;
  name: string;
  status: CvStatus;
  language: string;

  first_name?: string | null;
  last_name?: string | null;
  headline?: string | null;
  photo_url?: string | null;
  email?: string | null;
  phone?: string | null;
  address?: string | null;
  city?: string | null;
  postal_code?: string | null;
  country?: string | null;
  region?: string | null;
  age?: number | null;
  birth_date?: string | null;
  driving_license?: string | null;
  nationality?: string | null;
  website_url?: string | null;
  portfolio_url?: string | null;
  linkedin_url?: string | null;
  github_url?: string | null;
  other_links: OtherLink[];
  visible_optional_fields: string[];

  professional_summary?: string | null;
  professional_objective?: string | null;
  years_experience?: number | null;

  target_job_title?: string | null;
  target_job_description?: string | null;
  target_sector?: string | null;
  target_experience_level?: ExperienceLevel | null;

  design_settings: DesignSettings;
  sections_order: CvSectionKey[];
  hidden_sections: CvSectionKey[];
  country_profile?: string | null;
  /** Modele choisi dans la bibliotheque de gabarits (etape "Choisir le modele de CV"). */
  template_id: string;

  experiences: CvExperience[];
  education_entries: CvEducation[];
  skills: CvSkill[];
  languages: CvLanguage[];
  certifications: CvCertification[];
  projects: CvProject[];
  custom_sections: CvCustomSection[];

  completeness_score: number;
  created_at: string;
  updated_at: string;
}

/** Sous-ensemble modifiable via `PATCH /cv/{id}` (tous les champs "plats"). */
export type CvUpdatePayload = Partial<
  Pick<
    Cv,
    | "name"
    | "status"
    | "language"
    | "first_name"
    | "last_name"
    | "headline"
    | "photo_url"
    | "email"
    | "phone"
    | "address"
    | "city"
    | "postal_code"
    | "country"
    | "region"
    | "age"
    | "birth_date"
    | "driving_license"
    | "nationality"
    | "website_url"
    | "portfolio_url"
    | "linkedin_url"
    | "github_url"
    | "other_links"
    | "visible_optional_fields"
    | "professional_summary"
    | "professional_objective"
    | "years_experience"
    | "target_job_title"
    | "target_job_description"
    | "target_sector"
    | "target_experience_level"
    | "design_settings"
    | "sections_order"
    | "hidden_sections"
    | "template_id"
  >
>;

export interface CvVersionSummary {
  id: number;
  label?: string | null;
  created_at: string;
}

export interface CvVersion extends CvVersionSummary {
  snapshot: Cv;
}
