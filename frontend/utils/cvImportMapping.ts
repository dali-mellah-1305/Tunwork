import { newClientId } from "@/utils/cvClientId";
import type {
  CvCertification,
  CvCustomSection,
  CvEducation,
  CvExperience,
  CvLanguage,
  CvProject,
  CvSkill,
  CvUpdatePayload,
  ContractType,
  CustomSectionKind,
  DatePrecision,
  LanguageLevel,
  LanguageScale,
  SkillCategory,
  SkillLevel,
} from "@/types/cv";
import type { CvImportDraft, CvImportSkillDetail } from "@/types/cvImport";
import { isValidOptionalUrl } from "@/utils/cvValidation";

const YEAR_ONLY_RE = /^\d{4}$/;
const MONTH_ONLY_RE = /^\d{4}-(0[1-9]|1[0-2])$/;
const FULL_DATE_RE = /^\d{4}-(0[1-9]|1[0-2])-([0-2]\d|3[01])$/;

function isFullIsoDate(value: string): boolean {
  if (!FULL_DATE_RE.test(value)) return false;
  const [year, month, day] = value.split("-").map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day;
}

export interface NormalizedImportDate {
  value: string | null;
  precision: DatePrecision | null;
}

/**
 * Convertit une date partielle en valeur technique SQL tout en conservant la
 * precision d'origine. Le premier jour n'est donc jamais presente comme une
 * information detectee dans l'editeur ou le document final.
 */
export function normalizeImportDateWithPrecision(
  value: string | null | undefined,
  declaredPrecision?: DatePrecision | null
): NormalizedImportDate {
  const trimmed = value?.trim() ?? "";
  if (!trimmed) return { value: null, precision: null };

  const inferred: DatePrecision | null = isFullIsoDate(trimmed)
    ? "day"
    : MONTH_ONLY_RE.test(trimmed)
      ? "month"
      : YEAR_ONLY_RE.test(trimmed)
        ? "year"
        : null;
  if (!inferred) return { value: null, precision: null };

  const precision = declaredPrecision ?? inferred;
  if (precision === "year") {
    return { value: `${trimmed.slice(0, 4)}-01-01`, precision };
  }
  if (precision === "month") {
    const month = inferred === "year" ? "01" : trimmed.slice(5, 7);
    return { value: `${trimmed.slice(0, 4)}-${month}-01`, precision };
  }
  // Une valeur seulement mensuelle/annuelle ne peut pas devenir precise au
  // jour sans information supplementaire.
  if (inferred !== "day") return { value: null, precision: null };
  return { value: trimmed, precision };
}

/** Facade historique : renvoie uniquement la valeur technique. */
export function normalizeImportDate(
  value: string | null | undefined,
  declaredPrecision?: DatePrecision | null
): string | null {
  return normalizeImportDateWithPrecision(value, declaredPrecision).value;
}

function keepValidEndDate(
  start: NormalizedImportDate,
  end: NormalizedImportDate,
  isCurrent = false
): NormalizedImportDate {
  if (isCurrent || (start.value && end.value && end.value < start.value)) {
    return { value: null, precision: null };
  }
  return end;
}

const DESCRIPTIVE_LEVELS: LanguageLevel[] = [
  "debutant",
  "intermediaire",
  "professionnel",
  "courant",
  "bilingue",
  "maternelle",
];

export function normalizeLanguageLevel(
  raw: string | null | undefined,
  declaredScale?: LanguageScale | null
): { level: LanguageLevel | null; scale: LanguageScale } {
  const trimmed = (raw ?? "").trim();
  if (!trimmed) return { level: null, scale: declaredScale ?? "descriptive" };
  if (/^[a-cA-C][1-2]$/.test(trimmed)) {
    return { level: trimmed.toUpperCase() as LanguageLevel, scale: "cecrl" };
  }
  const withoutAccents = trimmed.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  const match = DESCRIPTIVE_LEVELS.find((level) => level === withoutAccents);
  return match
    ? { level: match, scale: "descriptive" }
    : { level: null, scale: declaredScale ?? "descriptive" };
}

const SKILL_CATEGORIES: ReadonlySet<string> = new Set<SkillCategory>([
  "technique",
  "metier",
  "management",
  "outils",
  "soft_skills",
  "langage",
  "framework",
  "bibliotheque",
  "base_de_donnees",
  "cloud",
  "devops",
  "outil",
  "methodologie",
  "systeme",
  "fonctionnel",
  "soft_skill",
  "autre",
]);

function normalizeSkillCategory(value: string | null | undefined): SkillCategory {
  return value && SKILL_CATEGORIES.has(value) ? (value as SkillCategory) : "technique";
}

const SKILL_LEVELS: ReadonlySet<string> = new Set<SkillLevel>([
  "debutant",
  "intermediaire",
  "avance",
  "expert",
]);

function normalizeSkillLevel(value: string | null | undefined): SkillLevel | null {
  return value && SKILL_LEVELS.has(value) ? (value as SkillLevel) : null;
}

const CONTRACT_TYPES: ReadonlySet<string> = new Set<ContractType>([
  "cdi", "cdd", "stage", "alternance", "freelance", "interim", "benevolat", "autre",
]);

function normalizeContractType(value: string | null | undefined): ContractType | null {
  return value && CONTRACT_TYPES.has(value) ? (value as ContractType) : null;
}

const CUSTOM_SECTION_KINDS: ReadonlySet<string> = new Set<CustomSectionKind>([
  "benevolat",
  "associations",
  "publications",
  "conferences",
  "prix",
  "interets",
  "references",
  "formations_complementaires",
  "activites",
  "custom",
]);

function normalizeCustomSectionKind(value: string): CustomSectionKind {
  return CUSTOM_SECTION_KINDS.has(value) ? (value as CustomSectionKind) : "custom";
}

function validUrlOrNull(value: string | null | undefined): string | null {
  return value && isValidOptionalUrl(value) ? value : null;
}

function splitFullName(info: CvImportDraft["personal_info"]): { firstName: string | null; lastName: string | null } {
  const firstName = info.first_name?.trim() || null;
  const lastName = info.last_name?.trim() || null;
  const fullName = info.full_name?.trim();
  if ((firstName && lastName) || !fullName) return { firstName, lastName };
  if (firstName && fullName.toLocaleLowerCase("fr").startsWith(`${firstName.toLocaleLowerCase("fr")} `)) {
    return { firstName, lastName: fullName.slice(firstName.length).trim() || null };
  }
  if (lastName && fullName.toLocaleLowerCase("fr").endsWith(` ${lastName.toLocaleLowerCase("fr")}`)) {
    return { firstName: fullName.slice(0, -lastName.length).trim() || null, lastName };
  }
  if (firstName || lastName) return { firstName, lastName };
  const parts = fullName.split(/\s+/);
  if (parts.length === 1) return { firstName: parts[0], lastName: null };
  return { firstName: parts.slice(0, -1).join(" "), lastName: parts.at(-1) ?? null };
}

/** Mappe le brouillon d'import vers les payloads utilises par l'editeur. */
export function buildCorePatchFromDraft(draft: CvImportDraft): CvUpdatePayload {
  const info = draft.personal_info;
  const { firstName, lastName } = splitFullName(info);
  const optionalFields = [
    isFullIsoDate(info.birth_date?.trim() ?? "") ? "birth_date" : null,
    info.age != null ? "age" : null,
    info.driving_license ? "driving_license" : null,
    info.nationality ? "nationality" : null,
  ].filter(Boolean) as string[];

  return {
    first_name: firstName,
    last_name: lastName,
    headline: info.headline || null,
    email: info.email || null,
    phone: info.phone || null,
    address: info.address || null,
    postal_code: info.postal_code || null,
    city: info.city || null,
    region: info.region || null,
    country: info.country || null,
    age: typeof info.age === "number" ? info.age : null,
    birth_date: isFullIsoDate(info.birth_date?.trim() ?? "") ? info.birth_date!.trim() : null,
    driving_license: info.driving_license || null,
    nationality: info.nationality || null,
    website_url: validUrlOrNull(info.website_url),
    portfolio_url: validUrlOrNull(info.portfolio_url),
    linkedin_url: validUrlOrNull(info.linkedin_url),
    github_url: validUrlOrNull(info.github_url),
    other_links: (info.other_links ?? [])
      .filter((link) => link.label.trim() && link.url.trim() && isValidOptionalUrl(link.url))
      .slice(0, 10)
      .map((link) => ({ label: link.label.trim(), url: link.url.trim() })),
    visible_optional_fields: optionalFields,
    professional_summary: draft.professional_summary || null,
    professional_objective: draft.professional_objective || null,
    years_experience: typeof draft.years_experience === "number" ? draft.years_experience : null,
    target_job_title: draft.target_job_title || null,
    target_job_description: draft.target_job_description || null,
    target_sector: draft.target_sector || null,
    target_experience_level: draft.target_experience_level || null,
  };
}

export function buildExperiencesFromDraft(draft: CvImportDraft): CvExperience[] {
  return (draft.experiences ?? [])
    .filter((exp) => exp.job_title?.trim() && exp.company?.trim())
    .slice(0, 30)
    .map((exp) => {
      const start = normalizeImportDateWithPrecision(exp.start_date, exp.start_date_precision);
      const end = keepValidEndDate(
        start,
        normalizeImportDateWithPrecision(exp.end_date, exp.end_date_precision),
        exp.is_current
      );
      return {
        client_id: newClientId(),
        job_title: exp.job_title.trim(),
        company: exp.company.trim(),
        city: exp.city ?? null,
        country: exp.country ?? null,
        contract_type: normalizeContractType(exp.contract_type),
        start_date: start.value,
        start_date_precision: start.precision,
        end_date: end.value,
        end_date_precision: end.precision,
        is_current: Boolean(exp.is_current),
        description: exp.description ?? null,
        missions: (exp.missions ?? []).slice(0, 30),
        achievements: (exp.achievements ?? []).slice(0, 30),
        technologies: (exp.technologies ?? []).slice(0, 30),
      };
    });
}

export function buildEducationFromDraft(draft: CvImportDraft): CvEducation[] {
  return (draft.education ?? [])
    .filter((edu) => edu.degree?.trim() && edu.institution?.trim())
    .slice(0, 30)
    .map((edu) => {
      const start = normalizeImportDateWithPrecision(edu.start_date, edu.start_date_precision);
      const end = keepValidEndDate(
        start,
        normalizeImportDateWithPrecision(edu.end_date, edu.end_date_precision),
        edu.is_current
      );
      return {
        client_id: newClientId(),
        degree: edu.degree.trim(),
        institution: edu.institution.trim(),
        field_of_study: edu.field_of_study ?? null,
        city: edu.city ?? null,
        country: edu.country ?? null,
        start_date: start.value,
        start_date_precision: start.precision,
        end_date: end.value,
        end_date_precision: end.precision,
        is_current: Boolean(edu.is_current),
        description: edu.description ?? null,
        honors: edu.honors ?? null,
        projects: (edu.projects ?? []).slice(0, 30),
      };
    });
}

export function buildSkillsFromDraft(draft: CvImportDraft): CvSkill[] {
  const rich = (draft.skill_details ?? []).filter((skill) => skill.name?.trim());
  // `skills` reste un contrat de compatibilite et peut contenir des valeurs
  // que le modele n'a pas enrichies dans `skill_details`. Fusionner les deux
  // representations evite de perdre ces competences au moment du PUT, tout en
  // donnant la priorite aux metadonnees riches en cas de doublon.
  const richNames = new Set(rich.map((skill) => skill.name.trim().toLocaleLowerCase("fr")));
  const legacyOnly: CvImportSkillDetail[] = (draft.skills ?? [])
    .filter((name) => name?.trim() && !richNames.has(name.trim().toLocaleLowerCase("fr")))
    .map((name) => ({ name, category: "technique" }));
  const source: CvImportSkillDetail[] = [...rich, ...legacyOnly];
  const seen = new Set<string>();
  return source.flatMap((skill) => {
    const name = skill.name.trim();
    const key = name.toLocaleLowerCase("fr");
    if (seen.has(key)) return [];
    seen.add(key);
    return [{
      client_id: newClientId(),
      name,
      category: normalizeSkillCategory(skill.category),
      level: normalizeSkillLevel(skill.level),
      years_experience: skill.years_experience ?? null,
    }];
  }).slice(0, 30);
}

export function buildLanguagesFromDraft(draft: CvImportDraft): CvLanguage[] {
  return (draft.languages ?? []).filter((lang) => lang.name?.trim()).slice(0, 30).map((lang) => {
    const { level, scale } = normalizeLanguageLevel(lang.level, lang.level_scale);
    return { client_id: newClientId(), name: lang.name.trim(), level_scale: scale, level };
  });
}

export function buildCertificationsFromDraft(draft: CvImportDraft): CvCertification[] {
  return (draft.certifications ?? []).filter((cert) => cert.name?.trim()).slice(0, 30).map((cert) => {
    const issue = normalizeImportDateWithPrecision(cert.issue_date, cert.issue_date_precision);
    const expiry = keepValidEndDate(
      issue,
      normalizeImportDateWithPrecision(cert.expiry_date, cert.expiry_date_precision)
    );
    return {
      client_id: newClientId(),
      name: cert.name.trim(),
      issuer: cert.issuer ?? null,
      issue_date: issue.value,
      issue_date_precision: issue.precision,
      expiry_date: expiry.value,
      expiry_date_precision: expiry.precision,
      credential_id: cert.credential_id ?? null,
      url: validUrlOrNull(cert.url),
    };
  });
}

export function buildProjectsFromDraft(draft: CvImportDraft): CvProject[] {
  return (draft.projects ?? []).filter((project) => project.name?.trim()).slice(0, 30).map((project) => {
    const start = normalizeImportDateWithPrecision(project.start_date, project.start_date_precision);
    const end = keepValidEndDate(
      start,
      normalizeImportDateWithPrecision(project.end_date, project.end_date_precision)
    );
    return {
      client_id: newClientId(),
      name: project.name.trim(),
      role: project.role ?? null,
      description: project.description ?? null,
      technologies: (project.technologies ?? []).slice(0, 30),
      url: validUrlOrNull(project.url),
      repository_url: validUrlOrNull(project.repository_url),
      start_date: start.value,
      start_date_precision: start.precision,
      end_date: end.value,
      end_date_precision: end.precision,
      achievements: (project.achievements ?? []).slice(0, 30),
    };
  });
}

export function buildCustomSectionsFromDraft(draft: CvImportDraft): CvCustomSection[] {
  return (draft.custom_sections ?? []).filter((section) => section.title?.trim()).map((section) => ({
    client_id: newClientId(),
    kind: normalizeCustomSectionKind(section.kind),
    title: section.title.trim(),
    is_visible: section.is_visible ?? true,
    entries: (section.entries ?? []).slice(0, 50).map((entry) => ({
      client_id: newClientId(),
      title: entry.title ?? null,
      subtitle: entry.subtitle ?? null,
      organization: entry.organization ?? null,
      location: entry.location ?? null,
      // Les sections personnalisees ne persistent pas de precision : seules
      // les dates réellement completes sont donc admises.
      start_date: isFullIsoDate(entry.start_date?.trim() ?? "") ? entry.start_date!.trim() : null,
      end_date: isFullIsoDate(entry.end_date?.trim() ?? "") ? entry.end_date!.trim() : null,
      description: entry.description ?? null,
      url: validUrlOrNull(entry.url),
      extra: entry.extra
        ? Object.fromEntries(
            Object.entries(entry.extra).map(([key, value]) => [
              key,
              typeof value === "string" ? value : JSON.stringify(value),
            ])
          )
        : null,
    })),
  }));
}

/** Avertissements frontend produits avant les appels PUT stricts. */
export function getImportMappingWarnings(draft: CvImportDraft): string[] {
  const warnings: string[] = [];
  const incompleteExperiences = (draft.experiences ?? []).filter(
    (exp) => !exp.job_title?.trim() || !exp.company?.trim()
  ).length;
  const incompleteEducation = (draft.education ?? []).filter(
    (edu) => !edu.degree?.trim() || !edu.institution?.trim()
  ).length;
  if (incompleteExperiences > 0) {
    warnings.push(
      `${incompleteExperiences} expérience(s) incomplète(s) ne seront pas importées (poste et entreprise requis).`
    );
  }
  if (incompleteEducation > 0) {
    warnings.push(
      `${incompleteEducation} formation(s) incomplète(s) ne seront pas importées (diplôme et établissement requis).`
    );
  }
  return warnings;
}
