import type { DatePrecision } from "@/types/cv";

export function formatCvDate(value: string, precision: DatePrecision | null | undefined = "day"): string {
  const [year, month, day] = value.split("-").map(Number);
  if (!year) return value;
  if (precision === "year") return String(year);
  if (!month) return String(year);
  const date = new Date(year, month - 1, day || 1);
  if (precision === "month") {
    return new Intl.DateTimeFormat("fr-FR", { month: "short", year: "numeric" }).format(date);
  }
  return new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", year: "numeric" }).format(date);
}

export function formatDateRange(
  startDate: string | null | undefined,
  endDate: string | null | undefined,
  isCurrent = false,
  startPrecision?: DatePrecision | null,
  endPrecision?: DatePrecision | null
): string {
  const start = startDate ? formatCvDate(startDate, startPrecision) : "";
  const end = isCurrent ? "Aujourd'hui" : endDate ? formatCvDate(endDate, endPrecision) : "";
  if (start && end) return `${start} – ${end}`;
  return start || end || "";
}
