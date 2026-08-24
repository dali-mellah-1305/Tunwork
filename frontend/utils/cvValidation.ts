const URL_RE = /^https?:\/\/\S+$/i;

/** Doit rester coherent avec la regle serveur (`app/schemas/common.py#validate_optional_url`). */
export function isValidUrl(value: string): boolean {
  return URL_RE.test(value.trim());
}

export function isValidOptionalUrl(value: string | null | undefined): boolean {
  if (!value || value.trim().length === 0) return true;
  return isValidUrl(value);
}

/** Doit rester coherent avec `app/schemas/common.py#validate_date_range`. */
export function isDateRangeValid(
  startDate: string | null | undefined,
  endDate: string | null | undefined,
  isCurrent = false
): boolean {
  if (isCurrent && endDate) return false;
  if (startDate && endDate && endDate < startDate) return false;
  return true;
}

export interface FileValidationOptions {
  acceptedTypes: string[];
  maxSizeMb: number;
}

export function validateFile(file: File, options: FileValidationOptions): string | null {
  if (!options.acceptedTypes.includes(file.type)) {
    return "Format de fichier non pris en charge.";
  }
  if (file.size > options.maxSizeMb * 1024 * 1024) {
    return `Le fichier ne doit pas dépasser ${options.maxSizeMb} Mo.`;
  }
  return null;
}
