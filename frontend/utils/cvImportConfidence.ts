import type { CvImportDraft } from "@/types/cvImport";

/**
 * Fait le pont entre la confiance d'extraction (`field_evidence`, propre au
 * brouillon d'import, jamais persistee sur le modele canonique `Cv`) et
 * l'editeur, ou l'utilisateur corrige les donnees importees. Volontairement
 * ephemere (sessionStorage, pas de champ ajoute au CV) : la confiance n'a de
 * sens que pendant la verification post-import (voir memoire projet
 * "cv-import-parsing-accuracy" — decision deliberee de ne jamais l'exposer
 * comme un champ permanent du CV).
 *
 * Seuil aligne sur celui deja utilise par `ImportSummary.tsx` pour son panneau
 * de preuves ("À vérifier" sous 80% de confiance).
 */
const LOW_CONFIDENCE_THRESHOLD = 0.8;

const SUMMARY_FIELD_NAMES = new Set(["professional_summary", "professional_objective"]);

export interface ImportFieldWarnings {
  personal: string[];
  summaryFields: string[];
  /** `client_id` (pas un indice de tableau) : reste correct apres un reordonnancement drag-and-drop. */
  experiences: string[];
  education: string[];
  projects: string[];
  certifications: string[];
  languages: string[];
}

const EMPTY_WARNINGS: ImportFieldWarnings = {
  personal: [],
  summaryFields: [],
  experiences: [],
  education: [],
  projects: [],
  certifications: [],
  languages: [],
};

function lowConfidencePaths(evidence: CvImportDraft["field_evidence"]): string[] {
  return Object.entries(evidence ?? {})
    .filter(([, item]) => item.interpretation_confidence != null && item.interpretation_confidence < LOW_CONFIDENCE_THRESHOLD)
    .map(([path]) => path);
}

function collectPersonalFields(paths: string[]): string[] {
  const fields = paths.map((path) => /^\$\.personal_info\.([a-zA-Z_]+)/.exec(path)?.[1]);
  return Array.from(new Set(fields.filter((field): field is string => Boolean(field))));
}

function collectSummaryFields(paths: string[]): string[] {
  const fields = paths.map((path) => /^\$\.([a-zA-Z_]+)$/.exec(path)?.[1]);
  return Array.from(
    new Set(fields.filter((field): field is string => typeof field === "string" && SUMMARY_FIELD_NAMES.has(field)))
  );
}

function collectSectionIndices(paths: string[], section: string): Set<number> {
  const pattern = new RegExp(`^\\$\\.${section}\\[(\\d+)\\]`);
  const indices = new Set<number>();
  for (const path of paths) {
    const match = pattern.exec(path);
    if (match) indices.add(Number(match[1]));
  }
  return indices;
}

/**
 * Les tableaux d'import sont filtres (entrees incompletes retirees) avant
 * persistance dans l'editeur (voir `cvImportMapping.ts`, ex. `buildExperiencesFromDraft`).
 * Reproduit ici le meme predicat pour faire correspondre l'indice du
 * brouillon (celui des chemins de preuve) a l'indice final dans le tableau
 * persiste. Une derive entre les deux ne fait au pire manquer/deplacer un
 * badge (purement indicatif) — jamais perdre ou corrompre une donnee de CV.
 */
function keptIndices<T>(items: T[] | undefined, predicate: (item: T) => boolean, max = 30): number[] {
  const kept: number[] = [];
  (items ?? []).forEach((item, index) => {
    if (predicate(item)) kept.push(index);
  });
  return kept.slice(0, max);
}

/**
 * Convertit les indices "brouillon" portant une preuve peu fiable en
 * `client_id` du tableau final construit par `cvImportMapping.ts` — la seule
 * identite stable dans cet editeur (jamais l'id serveur, jamais l'indice :
 * les deux peuvent changer, cf. convention deja etablie pour dnd-kit/l'autosave).
 */
function toWarningClientIds(
  originalIndices: Set<number>,
  keptOriginalOrder: number[],
  builtItems: { client_id: string }[]
): string[] {
  const result: string[] = [];
  keptOriginalOrder.forEach((originalIndex, finalIndex) => {
    if (originalIndices.has(originalIndex) && builtItems[finalIndex]) {
      result.push(builtItems[finalIndex].client_id);
    }
  });
  return result;
}

export interface BuiltImportArrays {
  experiences: { client_id: string }[];
  education: { client_id: string }[];
  projects: { client_id: string }[];
  certifications: { client_id: string }[];
  languages: { client_id: string }[];
}

/**
 * Construit la carte des champs/entrées à faible confiance. `built` doit
 * etre EXACTEMENT ce que `buildExperiencesFromDraft`/etc. ont produit pour ce
 * meme `draft` (memes predicats de filtrage, meme ordre) : voir `ImportSummary.tsx`.
 */
export function buildImportFieldWarnings(draft: CvImportDraft, built: BuiltImportArrays): ImportFieldWarnings {
  const paths = lowConfidencePaths(draft.field_evidence);
  if (paths.length === 0) return EMPTY_WARNINGS;

  const experiencesKept = keptIndices(draft.experiences, (exp) => Boolean(exp.job_title?.trim() && exp.company?.trim()));
  const educationKept = keptIndices(draft.education, (edu) => Boolean(edu.degree?.trim() && edu.institution?.trim()));
  const projectsKept = keptIndices(draft.projects, (project) => Boolean(project.name?.trim()));
  const certificationsKept = keptIndices(draft.certifications, (cert) => Boolean(cert.name?.trim()));
  const languagesKept = keptIndices(draft.languages, (lang) => Boolean(lang.name?.trim()));

  return {
    personal: collectPersonalFields(paths),
    summaryFields: collectSummaryFields(paths),
    experiences: toWarningClientIds(collectSectionIndices(paths, "experiences"), experiencesKept, built.experiences),
    education: toWarningClientIds(collectSectionIndices(paths, "education"), educationKept, built.education),
    projects: toWarningClientIds(collectSectionIndices(paths, "projects"), projectsKept, built.projects),
    certifications: toWarningClientIds(
      collectSectionIndices(paths, "certifications"),
      certificationsKept,
      built.certifications
    ),
    languages: toWarningClientIds(collectSectionIndices(paths, "languages"), languagesKept, built.languages),
  };
}

function hasAnyWarning(warnings: ImportFieldWarnings): boolean {
  return (
    warnings.personal.length > 0 ||
    warnings.summaryFields.length > 0 ||
    warnings.experiences.length > 0 ||
    warnings.education.length > 0 ||
    warnings.projects.length > 0 ||
    warnings.certifications.length > 0 ||
    warnings.languages.length > 0
  );
}

function storageKey(cvId: number): string {
  return `cv-import-warnings:${cvId}`;
}

/** Stocke les avertissements pour un CV fraichement importe (sessionStorage : ephemere, prive a cet onglet). */
export function storeImportFieldWarnings(cvId: number, warnings: ImportFieldWarnings): void {
  if (!hasAnyWarning(warnings)) return;
  try {
    sessionStorage.setItem(storageKey(cvId), JSON.stringify(warnings));
  } catch {
    // best-effort : un badge de vérification en moins n'affecte jamais les données du CV.
  }
}

export function readImportFieldWarnings(cvId: number): ImportFieldWarnings | null {
  try {
    const raw = sessionStorage.getItem(storageKey(cvId));
    return raw ? (JSON.parse(raw) as ImportFieldWarnings) : null;
  } catch {
    return null;
  }
}

/** À appeler une fois l'utilisateur a explicitement valide/finalise le CV : la vérification est terminée. */
export function clearImportFieldWarnings(cvId: number): void {
  try {
    sessionStorage.removeItem(storageKey(cvId));
  } catch {
    // ignore
  }
}
