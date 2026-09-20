"use client";

import { Checkbox } from "@/components/ui/Checkbox";
import { Select } from "@/components/ui/Select";
import type { TemplateFamily } from "@/types/cvTemplate";
import styles from "./TemplateFilters.module.css";

const FAMILY_OPTIONS: { value: TemplateFamily | "all"; label: string }[] = [
  { value: "cavi", label: "Collection créative" },
  { value: "all", label: "Toutes" },
  { value: "executive", label: "Exécutif" },
  { value: "ats_canadian", label: "Canadien ATS" },
  { value: "europass", label: "Europass" },
];

export interface TemplateFilterState {
  family: TemplateFamily | "all";
  atsOnly: boolean;
  noPhotoOnly: boolean;
  market: string;
}

interface TemplateFiltersProps {
  value: TemplateFilterState;
  onChange: (value: TemplateFilterState) => void;
  markets: string[];
}

/** Filtres de la bibliotheque (masques par l'appelant tant que peu de modeles
 * sont visibles - voir plan4.md §17). */
export function TemplateFilters({ value, onChange, markets }: TemplateFiltersProps) {
  return (
    <div className={styles.root}>
      <div className={styles.chips} role="group" aria-label="Filtrer par famille">
        {FAMILY_OPTIONS.map((option) => (
          <button
            key={option.value}
            type="button"
            className={[styles.chip, value.family === option.value ? styles.chipActive : ""]
              .filter(Boolean)
              .join(" ")}
            aria-pressed={value.family === option.value}
            onClick={() => onChange({ ...value, family: option.value })}
          >
            {option.label}
          </button>
        ))}
      </div>

      <div className={styles.row}>
        <Checkbox
          id="template-filter-ats"
          label="Compatible ATS"
          checked={value.atsOnly}
          onChange={(event) => onChange({ ...value, atsOnly: event.target.checked })}
        />
        <Checkbox
          id="template-filter-no-photo"
          label="Sans photo"
          checked={value.noPhotoOnly}
          onChange={(event) => onChange({ ...value, noPhotoOnly: event.target.checked })}
        />
        <label className={styles.selectLabel}>
          Marché
          <Select
            aria-label="Filtrer par marché"
            value={value.market}
            onChange={(event) => onChange({ ...value, market: event.target.value })}
          >
            <option value="all">Tous</option>
            {markets.map((market) => (
              <option key={market} value={market}>
                {market}
              </option>
            ))}
          </Select>
        </label>
      </div>
    </div>
  );
}
