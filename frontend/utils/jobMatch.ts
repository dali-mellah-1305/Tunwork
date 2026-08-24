/**
 * Classification du score de compatibilite (0-100) d'une offre recommandee.
 * Centralise ici pour rester coherent entre le badge de la card et les
 * onglets de filtre de la page `Offres recommandees`.
 */

export type MatchLevel = "excellent" | "very-good" | "good" | "low";

export interface MatchLevelInfo {
  level: MatchLevel;
  label: string;
}

const THRESHOLDS: { min: number; level: MatchLevel; label: string }[] = [
  { min: 85, level: "excellent", label: "Excellent match" },
  { min: 70, level: "very-good", label: "Très bon match" },
  { min: 55, level: "good", label: "Bon match" },
  { min: 0, level: "low", label: "Compatibilité faible" },
];

export function getMatchLevel(score: number): MatchLevelInfo {
  const match = THRESHOLDS.find((entry) => score >= entry.min) ?? THRESHOLDS[THRESHOLDS.length - 1];
  return { level: match.level, label: match.label };
}
