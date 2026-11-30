import type {
  CoverLetter,
  LetterLanguage,
  LetterLength,
  LetterSender,
  LetterTone,
  LetterType,
} from "@/types/coverLetter";

export const LETTERS_PATH = "/dashboard/letters";
export const NEW_LETTER_PATH = `${LETTERS_PATH}/new`;

export const LETTER_TYPE_OPTIONS: ReadonlyArray<{ value: LetterType; label: string }> = [
  { value: "classic", label: "Candidature classique" },
  { value: "internship", label: "Stage" },
  { value: "apprenticeship", label: "Alternance" },
  { value: "first_job", label: "Premier emploi" },
  { value: "career_change", label: "Reconversion professionnelle" },
  { value: "spontaneous", label: "Candidature spontanée" },
];

export const LETTER_TONE_OPTIONS: ReadonlyArray<{ value: LetterTone; label: string }> = [
  { value: "professional", label: "Professionnel" },
  { value: "formal", label: "Formel" },
  { value: "dynamic", label: "Dynamique" },
  { value: "persuasive", label: "Persuasif" },
  { value: "natural", label: "Naturel" },
];

export const LETTER_LANGUAGE_OPTIONS: ReadonlyArray<{ value: LetterLanguage; label: string }> = [
  { value: "fr", label: "Français" },
  { value: "en", label: "English" },
];

export const LETTER_LENGTH_OPTIONS: ReadonlyArray<{ value: LetterLength; label: string; hint: string }> = [
  { value: "short", label: "Courte", hint: "environ 200 mots" },
  { value: "standard", label: "Standard", hint: "environ 300 mots" },
  { value: "detailed", label: "Détaillée", hint: "environ 400 mots" },
];

export function optionLabel(options: ReadonlyArray<{ value: string; label: string }>, value: string): string {
  return options.find((option) => option.value === value)?.label ?? value;
}

/** Type de lettre propose par defaut selon le contrat de l'offre (le candidat reste libre de le changer). */
export function defaultLetterType(contractType: string | null | undefined, hasJob: boolean): LetterType {
  if (!hasJob) return "spontaneous";
  const contract = (contractType ?? "").toLowerCase();
  if (contract.includes("stage")) return "internship";
  if (contract.includes("alternance") || contract.includes("apprenti")) return "apprenticeship";
  return "classic";
}

/** Parametres d'URL du generateur : une offre de la base (`jobId`) ou une offre recommandee (`jobUrl`). */
export interface NewLetterParams {
  jobId?: number;
  jobUrl?: string;
  title?: string;
  company?: string;
  location?: string;
  contract?: string;
  cvId?: number;
}

export function newLetterHref(params: NewLetterParams = {}): string {
  const query = new URLSearchParams();
  if (params.jobId !== undefined) query.set("jobId", String(params.jobId));
  if (params.jobUrl) query.set("jobUrl", params.jobUrl);
  if (params.title) query.set("title", params.title);
  if (params.company) query.set("company", params.company);
  if (params.location) query.set("location", params.location);
  if (params.contract) query.set("contract", params.contract);
  if (params.cvId !== undefined) query.set("cvId", String(params.cvId));
  const suffix = query.toString();
  return suffix ? `${NEW_LETTER_PATH}?${suffix}` : NEW_LETTER_PATH;
}

function positiveInt(value: string | null): number | undefined {
  if (!value || !/^\d{1,9}$/.test(value)) return undefined;
  const parsed = Number(value);
  return parsed > 0 ? parsed : undefined;
}

/** Lecture defensive des parametres d'URL (jamais fait confiance : bornes, types, schema http(s)). */
export function readNewLetterParams(search: URLSearchParams): NewLetterParams {
  const url = search.get("jobUrl");
  const text = (key: string, max: number) => search.get(key)?.trim().slice(0, max) || undefined;
  return {
    jobId: positiveInt(search.get("jobId")),
    jobUrl: url && /^https?:\/\/\S+$/i.test(url) && url.length <= 2000 ? url : undefined,
    title: text("title", 200),
    company: text("company", 200),
    location: text("location", 120),
    contract: text("contract", 80),
    cvId: positiveInt(search.get("cvId")),
  };
}

/**
 * Retour apres connexion : seule la page du generateur (avec ses parametres) est reprise, jamais une URL
 * arbitraire (meme prudence que `billingReturn` pour les paiements).
 */
export function letterReturn(value: string | null): string | null {
  if (!value || !value.startsWith(`${NEW_LETTER_PATH}`) || value.includes("\\")) return null;
  const url = new URL(value, "https://tunwork.invalid");
  if (url.origin !== "https://tunwork.invalid" || url.pathname !== NEW_LETTER_PATH) return null;
  return `${url.pathname}${url.search}`;
}

export function letterLoginHref(target: string, authenticated: boolean): string {
  return authenticated ? target : `/login?next=${encodeURIComponent(target)}`;
}

export function senderLines(sender: LetterSender): string[] {
  return [sender.full_name, sender.address, sender.location, sender.phone, sender.email].filter(
    (line): line is string => Boolean(line)
  );
}

export function paragraphsOf(body: string): string[] {
  return body
    .split(/\n\s*\n/)
    .map((part) => part.trim())
    .filter(Boolean);
}

/** Date affichee dans l'apercu, dans la langue de la lettre (le fichier exporte utilise celle du jour d'export). */
export function formatLetterDate(language: LetterLanguage, date: Date = new Date()): string {
  return new Intl.DateTimeFormat(language === "fr" ? "fr-FR" : "en-GB", { dateStyle: "long" }).format(date);
}

/** Texte brut copie dans le presse-papiers : objet, formule d'appel, corps, formule de politesse, signature. */
export function letterToPlainText(letter: Pick<CoverLetter, "subject" | "salutation" | "body" | "closing" | "language" | "sender">): string {
  const label = letter.language === "fr" ? "Objet :" : "Subject:";
  const parts = [`${label} ${letter.subject}`, letter.salutation, letter.body.trim(), letter.closing];
  if (letter.sender.full_name) parts.push(letter.sender.full_name);
  return parts.join("\n\n");
}

export function wordCount(text: string): number {
  const trimmed = text.trim();
  return trimmed ? trimmed.split(/\s+/).length : 0;
}

/** Declenche le telechargement d'un fichier deja recupere (blob). */
export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
