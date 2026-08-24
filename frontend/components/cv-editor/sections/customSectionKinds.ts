import type { CustomSectionKind } from "@/types/cv";

export const CUSTOM_SECTION_KIND_LABELS: Record<CustomSectionKind, string> = {
  benevolat: "Bénévolat",
  associations: "Associations",
  publications: "Publications",
  conferences: "Conférences",
  prix: "Prix et distinctions",
  interets: "Centres d'intérêt",
  references: "Références",
  formations_complementaires: "Formations complémentaires",
  activites: "Activités extra-professionnelles",
  custom: "Section personnalisée",
};

export const CUSTOM_SECTION_KIND_OPTIONS = Object.entries(CUSTOM_SECTION_KIND_LABELS).map(([value, label]) => ({
  value: value as CustomSectionKind,
  label,
}));

/** Les entrées de ce genre n'utilisent que `title`, rendu comme un simple tag (ex. centres d'intérêt). */
export function isTagOnlyKind(kind: CustomSectionKind): boolean {
  return kind === "interets";
}
